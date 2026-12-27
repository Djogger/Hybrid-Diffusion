from contextlib import asynccontextmanager
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi_offline import FastAPIOffline

from .db.database import Base, engine
from .db import models
from .routes import router
from .model.DiT_model import model_init

@asynccontextmanager
async def lifespan(app: FastAPIOffline):
    Base.metadata.create_all(bind=engine)
    
    model, device = model_init()
    app.state.model = model
    app.state.device = device
    
    yield
    
    app.state.model = None


app = FastAPIOffline(
    title="DiT MNIST",
    description="Вход через POST /token. Вставьте access_token в Authorize и проверьте GET /me.",
    lifespan=lifespan
)

app.include_router(router)

app.mount(
    "/",
    StaticFiles(directory=Path(__file__).parent / "static", html=True),
    name="static"
)
