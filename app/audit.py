"""Журнал действий: вход, выход, изменения данных, ошибки. Пишется в БД аутентификации."""
from flask import g, request
from .db import auth_db


def log(action, details="", ok=True, login=None):
    db = auth_db()
    try:
        user = g.get("user")
        db.execute(
            """INSERT INTO журнал (пользователь_id, логин, действие, детали, успешно, ip)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (user["пользователь_id"] if user else None,
             login or (user["логин"] if user else None),
             action, details[:500], ok, request.remote_addr))
        db.commit()
    except Exception:
        # журнал не должен ронять само приложение
        db.rollback()
