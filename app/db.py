"""Подключения к базам данных. Одно соединение на запрос, закрывается автоматически."""
import psycopg
from psycopg.rows import dict_row
from flask import g
from .config import APP_DB, AUTH_DB


def app_db():
    """Основная БД (данные предметной области)."""
    if "app_db" not in g:
        g.app_db = psycopg.connect(**APP_DB, row_factory=dict_row)
    return g.app_db


def auth_db():
    """Отдельная БД: пользователи, роли, права, журнал."""
    if "auth_db" not in g:
        g.auth_db = psycopg.connect(**AUTH_DB, row_factory=dict_row)
    return g.auth_db


def close_dbs(_exc=None):
    for key in ("app_db", "auth_db"):
        conn = g.pop(key, None)
        if conn is not None:
            conn.close()


def readonly_connection():
    """Отдельное соединение для ручного SQL. Только чтение и ограничение по времени."""
    conn = psycopg.connect(**APP_DB, row_factory=dict_row, options="-c statement_timeout=10000")
    conn.read_only = True
    return conn
