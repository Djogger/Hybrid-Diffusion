"""Здесь подключаются функции команды с согласованными входами и результатами."""

from fastapi import HTTPException


def generate(digit: int) -> str:
    raise HTTPException(503, "Генератор команды пока не подключён")


def start_experiment(start_epoch: int, end_epoch: int) -> int:
    raise HTTPException(503, "Запуск эксперимента пока не подключён")


def clear_history() -> int:
    raise HTTPException(503, "Удаление истории пока не подключено")
