"""Настройки приложения. Значения берутся из файла .env (см. .env.example)."""
import os
from dotenv import load_dotenv

load_dotenv()

_host = os.getenv("APP_DB_HOST", "localhost")
_port = int(os.getenv("APP_DB_PORT", "5432"))
_user = os.getenv("APP_DB_USER", "postgres")
_password = os.getenv("APP_DB_PASSWORD", "postgres")

# Основная БД и БД аутентификации живут на одном сервере, но это разные базы
APP_DB = dict(host=_host, port=_port, user=_user, password=_password,
              dbname=os.getenv("APP_DB_NAME", "projorg"))
AUTH_DB = dict(host=_host, port=_port, user=_user, password=_password,
               dbname=os.getenv("AUTH_DB_NAME", "projorg_auth"))

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret")
PAGE_SIZE = 15
