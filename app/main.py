"""Главная страница, настройки, смена пароля, справка."""
from flask import Blueprint, render_template, request, redirect, url_for, flash, g, session

from . import crud
from .audit import log
from .db import app_db, auth_db
from .i18n import t
from .schema import list_tables
from .security import can, login_required, check_password, hash_password, MAX_PASSWORD_BYTES
from .tables import _scope

bp = Blueprint("main", __name__)

FONT_SIZES = [14, 16, 18, 20]


@bp.route("/")
@login_required
def index():
    role = g.user["роль_код"]
    preferred = {
        "dept_head": "сотрудник",
        "hr_manager": "сотрудник",
        "chief_engineer": "оборудование",
    }.get(role, "проект")

    db = app_db()
    available = list_tables(db)
    table = next(
        (name for name in dict.fromkeys((preferred, "проект", "договор"))
         if name in available and can(name, "r")),
        None,
    )
    if table is None:
        return render_template("index.html", work=None)

    fields = {
        "проект": ("наименование", "дата_окончания"),
        "договор": ("организация_id", "дата_заключения"),
        "сотрудник": ("фамилия", "должность_id"),
        "оборудование": ("наименование", "тип_оборудования_id"),
    }
    title_field, detail_field = fields[table]
    rows, _, columns = crud.list_rows(db, table, page_size=5, scope=_scope(table))
    names = {column["name"] for column in columns}
    entries = []
    for row in rows:
        title = row.get(title_field)
        if table == "сотрудник":
            title = " ".join(row[field] for field in ("фамилия", "имя", "отчество") if row.get(field))
        detail = row.get(detail_field)
        if detail_field.startswith("дата_") and hasattr(detail, "strftime"):
            detail = detail.strftime("%d.%m.%Y")
        edit_url = None
        if can(table, "u"):
            edit_url = url_for("tables.edit", table=table,
                               **{f"pk{i}": value for i, value in enumerate(row["_pk"])})
        entries.append(dict(title=title or " · ".join(map(str, row["_pk"])),
                            detail=detail, edit_url=edit_url))

    work = dict(table=table, entries=entries,
                detail_field=detail_field if detail_field in names else None)
    return render_template("index.html", work=work)


@bp.route("/lang/<code>")
def set_lang(code):
    """Переключение языка на странице входа (для вошедших язык хранится в настройках)."""
    if code in ("ru", "en"):
        session["lang"] = code
    return redirect(request.referrer or url_for("main.index"))


@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        lang = request.form.get("lang")
        theme = request.form.get("theme")
        size = request.form.get("font_size", type=int)
        cb = request.form.get("colorblind") == "on"
        if lang in ("ru", "en") and theme in ("light", "dark") and size in FONT_SIZES:
            db = auth_db()
            db.execute("""UPDATE пользователь SET язык = %s, тема = %s, размер_шрифта = %s,
                          режим_дальтоников = %s WHERE пользователь_id = %s""",
                       (lang, theme, size, cb, g.user["пользователь_id"]))
            db.commit()
            log("settings", f"{lang}/{theme}/{size}/cb={cb}")
            session["lang"] = lang
            flash(t("saved"), "success")
            return redirect(url_for("main.settings"))
        flash(t("err_format"), "danger")
    return render_template("settings.html", font_sizes=FONT_SIZES)


@bp.route("/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        old = request.form.get("old", "")
        new = request.form.get("new", "")
        repeat = request.form.get("repeat", "")
        error = None
        if not old or not new or not repeat:
            error = t("login_empty")
        elif not check_password(old, g.user["пароль_хеш"]):
            error = t("pw_old_wrong")
            log("password_change_failed", "wrong old password", ok=False)
        elif new != repeat:
            error = t("pw_mismatch")
        elif len(new) < 6 or len(new.encode("utf-8")) > MAX_PASSWORD_BYTES:
            error = t("pw_length")
        elif new == old:
            error = t("pw_same")
        if error:
            flash(error, "danger")
        else:
            db = auth_db()
            db.execute("UPDATE пользователь SET пароль_хеш = %s WHERE пользователь_id = %s",
                       (hash_password(new), g.user["пользователь_id"]))
            db.commit()
            log("password_changed", "")
            flash(t("pw_changed"), "success")
            return redirect(url_for("main.index"))
    return render_template("password.html")


@bp.route("/help")
@login_required
def help_page():
    return render_template("help.html")


@bp.route("/about")
@login_required
def about():
    return render_template("about.html")
