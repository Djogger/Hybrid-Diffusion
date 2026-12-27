from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from . import schemas, services
from .auth import current_user, issue_token, require_admin

router = APIRouter()
login_error = {"model": schemas.Error, "description": "Ошибка входа или JWT"}
unavailable = {"model": schemas.Error, "description": "Функция команды не подключена"}

def get_model(request: Request):
    return request.app.state.model, request.app.state.device

ModelDep = Annotated[tuple, Depends(get_model)]

@router.get("/info", summary="Что делает сервис")
def info() -> schemas.Info:
    return schemas.Info()


@router.get("/health", summary="Проверить, отвечает ли API")
def health() -> schemas.Health:
    return schemas.Health()


@router.post("/token", summary="Войти и получить JWT на 30 минут", responses={401: login_error})
def login(data: schemas.Login) -> schemas.Token:
    """Скопируйте access_token без кавычек в Authorize. Swagger сам добавит Bearer."""
    return issue_token(data)


@router.get("/me", summary="Проверить свой JWT", responses={401: login_error})
def me(user: Annotated[schemas.User, Depends(current_user)]) -> schemas.User:
    return user


@router.post("/forward", summary="Запросить рисунок цифры", responses={503: unavailable})
def forward(data: schemas.Digit, user: Annotated[schemas.User, Depends(current_user)], model: ModelDep) -> schemas.Image:
    net, _ = model
    return schemas.Image(image_base64=services.generate(data.digit, user, net))


@router.get("/history", summary="Запросить историю генераций", responses={401: login_error})
def get_history(user: Annotated[schemas.User, Depends(current_user)]):
    return services.get_history(user)


@router.delete(
    "/history",
    summary="Очистить историю (только admin)",
    dependencies=[Depends(require_admin)],
    responses={
        401: login_error,
        503: unavailable,
        403: {"model": schemas.Error, "description": "Нет прав"},
        404: {"model": schemas.Error, "description": "История пуста"},
    },
)
def delete_history() -> schemas.Deleted:
    count = services.clear_history()
    if count == 0:
        raise HTTPException(404, "История уже пуста")
    return schemas.Deleted(deleted=count)
