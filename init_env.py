"""Один раз создать локальные учётные записи и ключ JWT."""

from pathlib import Path
from secrets import token_urlsafe

from argon2 import PasswordHasher


def main() -> None:
    target = Path(".env")
    if target.exists():
        raise SystemExit(".env уже существует. Оставляю его без изменений.")
    hasher = PasswordHasher()
    with target.open("x", encoding="utf-8") as file:
        target.chmod(0o600)
        file.write(f"JWT_SECRET={token_urlsafe(48)}\n")
        for user in ("student", "admin"):
            password = token_urlsafe(16)
            file.write(f"{user.upper()}_HASH='{hasher.hash(password)}'\n")
            print(f"{user}  {password}")

        file.write("\nWEIGHTS_PATH=api/model/weights/dit_mnist.pth\n")
        file.write("TEXT_BANK_WEIGHTS=api/model/weights/text_bank.pt\n")


if __name__ == "__main__":
    main()
