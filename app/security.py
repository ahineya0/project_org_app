import hmac
import secrets
from functools import wraps

import bcrypt
from flask import g, session, request, abort, redirect, url_for

from .db import auth_db, app_db

MAX_PASSWORD_BYTES = 72  # ограничение bcrypt


def hash_password(password):
    """Пароль в БД хранится только в виде bcrypt-хеша (соль встроена в сам хеш)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def check_password(password, hashed):
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "").encode("utf-8")
        real = session.get("csrf", "").encode("utf-8")
        if not real or not hmac.compare_digest(sent, real):
            abort(400)


def load_user():
    """Вызывается перед каждым запросом и достаёт пользователя с его правами из БД аутентификации."""
    g.user = None
    g.perms = {}
    uid = session.get("uid")
    if not uid:
        return
    db = auth_db()
    user = db.execute(
        """SELECT u.*, r.код AS роль_код, r.название AS роль_название,
                  r.название_en AS роль_название_en
           FROM пользователь u JOIN роль r USING (роль_id)
           WHERE u.пользователь_id = %s AND u.активен""", (uid,)).fetchone()
    if not user:
        session.clear()
        return
    g.user = user
    rows = db.execute("SELECT таблица, права FROM права_ролей WHERE роль_id = %s",
                      (user["роль_id"],)).fetchall()
    g.perms = {r["таблица"]: r["права"] for r in rows}


def is_admin():
    return bool(g.get("user")) and g.user["роль_код"] == "admin"


def can(table, action):
    if not g.get("user"):
        return False
    if is_admin():
        return True
    return action in g.perms.get(table, "")


def require(table, action):
    if not can(table, action):
        abort(403)


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not g.get("user"):
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapper


def roles_required(*codes):
    """Доступ только для перечисленных ролей (администратор проходит всегда)."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if g.user["роль_код"] != "admin" and g.user["роль_код"] not in codes:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator


def current_dept_id():
    """Отдел сотрудника, привязанного к учётной записи (нужен начальнику отдела)."""
    if "dept_id" not in g:
        g.dept_id = None
        emp = g.user["сотрудник_id"] if g.get("user") else None
        if emp:
            row = app_db().execute("SELECT отдел_id FROM сотрудник WHERE сотрудник_id = %s",
                                   (emp,)).fetchone()
            g.dept_id = row["отдел_id"] if row else None
    return g.dept_id
