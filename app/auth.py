from flask import Blueprint, render_template, request, session, redirect, url_for, flash, g

from .audit import log
from .db import auth_db
from .i18n import t
from .security import check_password

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("main.index"))
    if request.method == "POST":
        login_name = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        if not login_name or not password:
            flash(t("login_empty"), "warning")
        else:
            user = auth_db().execute("SELECT * FROM пользователь WHERE логин = %s", (login_name,)).fetchone()
            if not user or not check_password(password, user["пароль_хеш"]):
                log("login_failed", "wrong login or password", ok=False, login=login_name)
                flash(t("login_wrong"), "danger")
            elif not user["активен"]:
                log("login_failed", "account disabled", ok=False, login=login_name)
                flash(t("login_disabled"), "danger")
            else:
                lang = session.get("lang", "ru")
                session.clear()  # новая сессия после входа
                session["uid"] = user["пользователь_id"]
                session["lang"] = lang
                g.user = user
                log("login", "")
                return redirect(url_for("main.index"))
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    if g.user:
        log("logout", "")
    lang = session.get("lang", "ru")
    session.clear()
    session["lang"] = lang
    return redirect(url_for("auth.login"))
