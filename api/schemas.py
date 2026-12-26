from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class Info(BaseModel):
    purpose: str = "Генерация изображений рукописных цифр от 0 до 9"
    model: str = "Diffusion Transformer (DiT), MNIST, 28 × 28"


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Login(Input):
    username: str = Field(examples=["student"])
    password: SecretStr


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class User(BaseModel):
    username: Literal["student", "admin"]


class Digit(Input):
    digit: int = Field(ge=0, le=9, examples=[4])


class Image(BaseModel):
    image_base64: str = Field(description="Изображение PNG в виде строки Base64")


class Epochs(Input):
    start_epoch: int = Field(ge=1, examples=[1])
    end_epoch: int = Field(ge=1, examples=[5])


class Experiment(BaseModel):
    id: int


class Deleted(BaseModel):
    deleted: int


class Error(BaseModel):
    detail: str
