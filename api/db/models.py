from datetime import datetime
from sqlalchemy import String, ForeignKey, CheckConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

class Accounts(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)

    username: Mapped[str] = mapped_column(unique=True)

    password: Mapped[str]

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

class Prompts(Base):
    __tablename__ = "prompts"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)

    prompt_description: Mapped[int] = mapped_column(CheckConstraint("prompt_description >= 0 AND prompt_description <= 9"))

    generation: Mapped[str]

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
