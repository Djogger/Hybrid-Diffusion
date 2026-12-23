import os
from time import time
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError

from .schemas import Login, Token, User

bearer = HTTPBearer(bearerFormat="JWT", auto_error=False)


def secret() -> str:
    key = os.environ["JWT_SECRET"]
    if len(key) < 32:
        raise RuntimeError("Нужен JWT_SECRET длиной от 32 символов")
    return key


def unauthorized() -> HTTPException:
    return HTTPException(401, "Нужен вход", headers={"WWW-Authenticate": "Bearer"})


def issue_token(data: Login) -> Token:
    if data.username not in ("student", "admin"):
        raise unauthorized()
    saved_hash = os.environ[data.username.upper() + "_HASH"]
    try:
        PasswordHasher().verify(saved_hash, data.password.get_secret_value())
    except VerifyMismatchError as exc:
        raise unauthorized() from exc
    payload: dict[str, str | int] = {"sub": data.username, "exp": int(time()) + 1800}
    token = jwt.encode(payload, secret(), algorithm="HS256")
    return Token(access_token=token)


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise unauthorized()
    try:
        payload = jwt.decode(
            credentials.credentials,
            secret(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        return User(username=payload["sub"])
    except (jwt.InvalidTokenError, ValidationError) as exc:
        raise unauthorized() from exc


def require_admin(user: Annotated[User, Depends(current_user)]) -> None:
    if user.username != "admin":
        raise HTTPException(403, "Требуются права admin")
