"""Администрирование: пользователи и просмотр журнала действий (только роль 'Администратор')."""
import re

import psycopg
from flask import Blueprint, render_template, request, redirect, url_for, flash, g

from .audit import log
from . import crud
from .db import auth_db, app_db
from .i18n import t
from .security import roles_required, hash_password, MAX_PASSWORD_BYTES

bp = Blueprint("admin", __name__, url_prefix="/admin")

LOGIN_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")


def _password_ok(pw):
    return 6 <= len(pw) and len(pw.encode("utf-8")) <= MAX_PASSWORD_BYTES


@bp.route("/users", methods=["GET", "POST"])
@roles_required()
def users():
    db = auth_db()
    if request.method == "POST":
        login_name = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        role_id = request.form.get("role_id", type=int)
        emp = request.form.get("employee_id", type=int)
        if not LOGIN_RE.match(login_name):
            flash(t("user_bad_login"), "danger")
        elif not _password_ok(password):
            flash(t("pw_length"), "danger")
        elif not role_id:
            flash(t("err_required"), "danger")
        else:
            try:
                db.execute("""INSERT INTO пользователь (логин, пароль_хеш, роль_id, сотрудник_id)
                              VALUES (%s, %s, %s, %s)""",
                           (login_name, hash_password(password), role_id, emp))
                db.commit()
                log("user_created", login_name)
                flash(t("created"), "success")
            except psycopg.errors.UniqueViolation:
                db.rollback()
                flash(t("db_unique"), "danger")
            except psycopg.Error as e:
                db.rollback()
                flash(t("db_other", msg=str(e).splitlines()[0]), "danger")
        return redirect(url_for("admin.users"))
    rows = db.execute("""SELECT u.*, r.название AS роль, r.название_en AS роль_en
                         FROM пользователь u JOIN роль r USING (роль_id) ORDER BY u.логин""").fetchall()
    roles = db.execute("SELECT * FROM роль ORDER BY роль_id").fetchall()
    employees = crud.options_for(app_db(), "сотрудник", "сотрудник_id")
    return render_template("admin_users.html", rows=rows, roles=roles, employees=employees)


@bp.route("/users/<int:uid>/toggle", methods=["POST"])
@roles_required()
def toggle(uid):
    if uid == g.user["пользователь_id"]:
        flash(t("user_self"), "warning")
    else:
        db = auth_db()
        db.execute("UPDATE пользователь SET активен = NOT активен WHERE пользователь_id = %s", (uid,))
        db.commit()
        log("user_toggled", str(uid))
        flash(t("updated"), "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:uid>/password", methods=["POST"])
@roles_required()
def reset_password(uid):
    password = request.form.get("password", "")
    if not _password_ok(password):
        flash(t("pw_length"), "danger")
    else:
        db = auth_db()
        db.execute("UPDATE пользователь SET пароль_хеш = %s WHERE пользователь_id = %s",
                   (hash_password(password), uid))
        db.commit()
        log("password_reset", str(uid))
        flash(t("pw_changed"), "success")
    return redirect(url_for("admin.users"))


@bp.route("/log")
@roles_required()
def journal():
    only_errors = request.args.get("errors") == "1"
    q = request.args.get("q", "").strip()
    where, params = [], []
    if only_errors:
        where.append("NOT успешно")
    if q:
        where.append("(логин ILIKE %s OR действие ILIKE %s OR детали ILIKE %s)")
        params += [f"%{q}%"] * 3
    sql = "SELECT * FROM журнал " + ("WHERE " + " AND ".join(where) if where else "")
    rows = auth_db().execute(sql + " ORDER BY время DESC LIMIT 300", params).fetchall()
    return render_template("admin_log.html", rows=rows, q=q, only_errors=only_errors)
