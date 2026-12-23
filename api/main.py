from fastapi_offline import FastAPIOffline

from .routes import router

app = FastAPIOffline(
    title="DiT MNIST",
    description="Вход через POST /token. Вставьте access_token в Authorize и проверьте GET /me.",
)
app.include_router(router)
