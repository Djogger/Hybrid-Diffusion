from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from . import schemas, team
from .auth import current_user, issue_token, require_admin

router = APIRouter()
login_error = {"model": schemas.Error, "description": "Ошибка входа или JWT"}
unavailable = {"model": schemas.Error, "description": "Функция команды не подключена"}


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
def forward(data: schemas.Digit) -> schemas.Image:
    return schemas.Image(image_base64=team.generate(data.digit))


@router.post(
    "/experiments",
    summary="Запустить эксперимент по диапазону эпох (нужен JWT)",
    status_code=201,
    dependencies=[Depends(current_user)],
    responses={
        401: login_error,
        503: unavailable,
        400: {"model": schemas.Error, "description": "Порядок эпох"},
    },
)
def experiment(data: schemas.Epochs) -> schemas.Experiment:
    if data.start_epoch > data.end_epoch:
        raise HTTPException(400, "Начальная эпоха больше конечной")
    number = team.start_experiment(data.start_epoch, data.end_epoch)
    return schemas.Experiment(id=number)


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
    count = team.clear_history()
    if count == 0:
        raise HTTPException(404, "История уже пуста")
    return schemas.Deleted(deleted=count)
