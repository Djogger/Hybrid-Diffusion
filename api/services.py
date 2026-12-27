"""Здесь подключаются функции команды с согласованными входами и результатами."""

from fastapi import HTTPException
from sqlalchemy import delete, select
from .db.database import SessionLocal
from .db.models import Accounts, Prompts
from.model.DiT_model import generate as dit_generate


def generate(digit: int, user, net) -> str:
    generated_img = dit_generate(net, digit)

    with SessionLocal.begin() as session:
        account = session.scalar(
            select(Accounts).where(Accounts.username == user.username)
        )

        if account is None:
            account = Accounts(username=user.username, password="jwt_auth_user")
            session.add(account)
            session.flush()
        
        new_prompt = Prompts(
            user_id=account.id,
            prompt_description=digit,
            generation=generated_img,
        )
        session.add(new_prompt)
        
        return generated_img
    

def get_history(user):
    with SessionLocal.begin() as session:
        stmt = (select(
                Prompts.id,
                Accounts.username,
                Prompts.prompt_description,
                Prompts.generation,
                Prompts.created_at,
            )
            .join(Accounts, Prompts.user_id == Accounts.id)
            .order_by(Prompts.created_at.desc())
        )

        if user.username != "admin":
            stmt = stmt.where(Accounts.username == user.username)

        rows = session.execute(stmt).all()

        return [
            {
                "id": row.id,
                "username": row.username,
                "prompt_description": row.prompt_description,
                "generation": row.generation,
                "created_at": row.created_at,
            }
            for row in rows
        ]


def clear_history() -> int:
    with SessionLocal.begin() as session:
        result = session.execute(delete(Prompts))
        return result.rowcount or 0
