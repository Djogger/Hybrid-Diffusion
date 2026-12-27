import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import OrderedDict
import math
import os
from pathlib import Path
import base64
import io
from PIL import Image

class DiT_Model(nn.Module):
    def __init__(self, img_size, patch_size, in_channels, embed_dim, depth, num_heads, text_embed_dim, tse_ratio, mlp_ratio):
        super().__init__()

        self.patch_size = patch_size
        self.in_channels = in_channels
        num_patches = (img_size // patch_size) ** 2

        self.x_embedder = nn.Conv2d(in_channels, embed_dim, kernel_size=patch_size, stride=patch_size)

        self.pos_embed = nn.Parameter(torch.zeros(1, num_patches, embed_dim))

        self.t_embedder = self.TimestepEmbedder(embed_dim, tse_ratio)

        self.text_proj = nn.Linear(text_embed_dim, embed_dim)

        self.blocks = nn.ModuleList([self.DiTBlock(embed_dim, num_heads, mlp_ratio) for _ in range(depth)])

        self.final_layer = self.FinalLayer(embed_dim, patch_size, in_channels)

        self._init_weights()

    def _init_weights(self):
        for block in self.blocks:
            nn.init.constant_(block.adaLN_modulation[-1].weight, 0)
            nn.init.constant_(block.adaLN_modulation[-1].bias, 0)

        nn.init.constant_(self.final_layer.adaLN_modulation[-1].weight, 0)
        nn.init.constant_(self.final_layer.adaLN_modulation[-1].bias, 0)

        nn.init.constant_(self.final_layer.linear.weight, 0)
        nn.init.constant_(self.final_layer.linear.bias, 0)

    def _unpatchify(self, x):
        B = x.shape[0]
        c = self.in_channels
        p = self.patch_size
        h = w = int(x.shape[1] ** 0.5)

        x = x.reshape(B, h, w, p, p, c)
        x = x.permute(0, 5, 1, 3, 2, 4).contiguous()

        return x.reshape(B, c, h * p, w * p)

    @staticmethod
    def _modulate(x, scale, shift):
        return x * (1 + scale.unsqueeze(1)) + shift.unsqueeze(1)

    class _MultiHeadAttention(nn.Module):
        def __init__(self, embed_dim, num_heads):
            if embed_dim % num_heads != 0:
                raise ValueError("Невозможно получить размерность пространства для голов.")

            super().__init__()

            self.num_heads = num_heads
            self.head_dim = embed_dim // num_heads
            self.Q_proj = nn.Linear(embed_dim, embed_dim)
            self.K_proj = nn.Linear(embed_dim, embed_dim)
            self.V_proj = nn.Linear(embed_dim, embed_dim)
            self.out_proj = nn.Linear(embed_dim, embed_dim)

        def forward(self, x):
            B, N, D = x.shape

            Q = self.Q_proj(x)
            K = self.K_proj(x)
            V = self.V_proj(x)

            Q = Q.reshape(B, N, self.num_heads, self.head_dim).permute(0, 2, 1, 3)
            K = K.reshape(B, N, self.num_heads, self.head_dim).permute(0, 2, 1, 3)
            V = V.reshape(B, N, self.num_heads, self.head_dim).permute(0, 2, 1, 3)

            attention_grade = (Q @ K.transpose(-2, -1)) / (self.head_dim ** 0.5)

            renewed_words_significance = nn.functional.softmax(attention_grade, dim=-1) @ V

            renewed_words_significance = renewed_words_significance \
                                            .permute(0, 2, 1, 3) \
                                            .contiguous() \
                                            .reshape(B, N, D)

            output = self.out_proj(renewed_words_significance)

            return output

    class TimestepEmbedder(nn.Module):
        def __init__(self, embed_dim, tse_ratio):
            if embed_dim % 2 != 0:
                raise ValueError("Невозможно разбить размерность кодирования на пары.")

            super().__init__()

            self.num_couples = embed_dim // 2

            positions = torch.arange(1001, dtype=torch.float32).unsqueeze(1)
            term = torch.exp((-2 * torch.arange(self.num_couples, dtype=torch.float32) / embed_dim) * math.log(10000))
            frequencies = positions * term
            self.register_buffer("frequencies", frequencies)

            self.tse_ratio = tse_ratio
            self.tse = nn.Sequential(
                OrderedDict([
                    ('linear1', nn.Linear(embed_dim, int(embed_dim * tse_ratio))),
                    ('activation', nn.GELU()),
                    ('linear2', nn.Linear(int(embed_dim * tse_ratio), embed_dim))
                ])
            )

        def forward(self, timestep):
            frequencies = self.frequencies[timestep]

            embeds = torch.cat([torch.sin(frequencies), torch.cos(frequencies)], dim=-1)

            return self.tse(embeds)

    class DiTBlock(nn.Module):
        def __init__(self, embed_dim, num_heads, mlp_ratio=4.0):
            super().__init__()

            self.norm1 = nn.LayerNorm(embed_dim, elementwise_affine=False, eps=1e-6)
            self.norm2 = nn.LayerNorm(embed_dim, elementwise_affine=False, eps=1e-6)
            self.attention = DiT_Model._MultiHeadAttention(embed_dim, num_heads)
            self.mlp = nn.Sequential(
                OrderedDict([
                    ('linear1', nn.Linear(embed_dim, int(embed_dim * mlp_ratio))),
                    ('activation1', nn.GELU()),
                    ('linear2', nn.Linear(int(embed_dim * mlp_ratio), embed_dim))
                ])
            )
            self.adaLN_modulation = nn.Sequential(
                OrderedDict([
                    ('activation2', nn.GELU()),
                    ('linear2', nn.Linear(embed_dim, 6 * embed_dim, bias=True))
                ])
            )

        def forward(self, x, c):
            scale_msa, shift_msa, gate_msa, scale_mlp, shift_mlp, gate_mlp = self.adaLN_modulation(c).chunk(6, dim=1)

            x_norm1 = DiT_Model._modulate(self.norm1(x), scale_msa, shift_msa)
            x = x + gate_msa.unsqueeze(1) * self.attention(x_norm1)

            x_norm2 = DiT_Model._modulate(self.norm2(x), scale_mlp, shift_mlp)
            x = x + gate_mlp.unsqueeze(1) * self.mlp(x_norm2)

            return x

    class FinalLayer(nn.Module):
        def __init__(self, embed_dim, patch_size, out_channels):
            super().__init__()

            self.norm = nn.LayerNorm(embed_dim, elementwise_affine=False, eps=1e-6)
            self.adaLN_modulation = nn.Sequential(
                OrderedDict([
                    ('activation2', nn.GELU()),
                    ('linear2', nn.Linear(embed_dim, 2 * embed_dim, bias=True))
                ])
            )
            self.linear = nn.Linear(embed_dim, patch_size * patch_size * out_channels)

        def forward(self, x, c):
            scale, shift = self.adaLN_modulation(c).chunk(2, dim=1)

            x = DiT_Model._modulate(self.norm(x), scale, shift)

            x = self.linear(x)

            return x

    def forward(self, x, t, text_emb):
        x = self.x_embedder(x).flatten(2).transpose(1, 2) + self.pos_embed

        c = self.t_embedder(t) + self.text_proj(text_emb)

        for block in self.blocks:
            x = block(x, c)

        x = self.final_layer(x, c)

        return self._unpatchify(x)

def model_init():
    model = DiT_Model(
        img_size=28,
        patch_size=2,
        in_channels=1,
        embed_dim=256,
        depth=6,
        num_heads=8,
        text_embed_dim=64,
        tse_ratio=4.0,
        mlp_ratio=4.0,
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    weights_path = Path(os.environ["WEIGHTS_PATH"])

    if not weights_path.is_file():
        raise FileNotFoundError(f"Файл с весами не найден: {weights_path}")

    state_dict = torch.load(weights_path, map_location=device, weights_only=True)

    model.load_state_dict(state_dict)
    model.to(device)
    model.eval()

    return model, device

@torch.inference_mode()
def generate(model, digit: int, timesteps: int = 1000) -> str:
    device = next(model.parameters()).device

    text_bank_weights_path = Path(os.environ["TEXT_BANK_WEIGHTS"])
    text_bank = torch.load(text_bank_weights_path, map_location=device, weights_only=True)
    text_emb = text_bank[torch.tensor([digit], device=device)]

    betas = torch.linspace(1e-4, 0.02, timesteps, device=device)
    alphas = 1.0 - betas
    alphas_cumprod = torch.cumprod(alphas, dim=0)

    x = torch.randn(1, 1, 28, 28, device=device)

    for i in reversed(range(timesteps)):
        t = torch.full((1,), i, device=device, dtype=torch.long)
        pred_noise = model(x, t, text_emb)

        alpha = alphas[i]
        alpha_hat = alphas_cumprod[i]
        beta = betas[i]

        noise = torch.randn_like(x) if i > 0 else torch.zeros_like(x)
        x = (1 / torch.sqrt(alpha)) * (
            x - ((1 - alpha) / torch.sqrt(1 - alpha_hat)) * pred_noise
        ) + torch.sqrt(beta) * noise

    x = (x.clamp(-1, 1) + 1) / 2
    img_array = (x.squeeze().cpu() * 255).to(torch.uint8).numpy()
    pil_img = Image.fromarray(img_array, mode="L")

    buffer = io.BytesIO()
    pil_img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")