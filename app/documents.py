"""Выходные документы: готовые запросы с параметрами и поле для ручного SQL."""
from datetime import date

import psycopg
from flask import Blueprint, render_template, request, abort, g

from . import crud
from .audit import log
from .db import app_db, readonly_connection
from .docdefs import DOCS, DOCS_BY_ID
from .exporter import export
from .i18n import t
from .security import login_required, roles_required, current_dept_id

bp = Blueprint("documents", __name__, url_prefix="/documents")

ROW_LIMIT = 1000          # сколько строк показывать на экране
SQL_ROLES = ("director",)  # кому доступен ручной SQL (администратору доступен всегда)


def available_docs():
    role = g.user["роль_код"]
    return [d for d in DOCS if role == "admin" or role in d["roles"]]


def _default(token):
    today = date.today()
    return {"today": today, "year_start": date(today.year, 1, 1)}.get(token, "")


def _read_params(doc, source):
    """Разбор параметров документа. Возвращает (значения для SQL, значения для формы, ошибки)."""
    values, shown, errs = {}, {}, {}
    for p in doc["params"]:
        raw = (source.get(p["name"]) or "").strip()
        shown[p["name"]] = raw
        if raw == "":
            if p.get("required"):
                errs[p["name"]] = t("err_required")
            values[p["name"]] = None
            continue
        try:
            if p["type"] in ("int", "select"):
                values[p["name"]] = int(raw)
            elif p["type"] == "date":
                values[p["name"]] = date.fromisoformat(raw)
            elif p["type"] == "choice":
                if raw not in p["choices"]:
                    raise ValueError
                values[p["name"]] = raw
            else:
                values[p["name"]] = raw
        except ValueError:
            errs[p["name"]] = t("err_format")
    # начальник отдела получает данные только своего отдела
    if g.user["роль_код"] == "dept_head":
        dept = current_dept_id()
        values["_dept"] = dept if dept is not None else -1
    else:
        values["_dept"] = None
    return values, shown, errs


def _run(sql_text, params, conn=None):
    """Выполняет запрос и возвращает (колонки, строки, обрезано ли)."""
    own = conn is None
    conn = conn or readonly_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql_text, params)
            columns = [c.name for c in cur.description]
            rows = cur.fetchmany(ROW_LIMIT + 1)
        return columns, rows[:ROW_LIMIT], len(rows) > ROW_LIMIT
    finally:
        if own:
            conn.close()


@bp.route("/")
@login_required
def index():
    return render_template("documents.html", docs=available_docs())


@bp.route("/sql", methods=["GET", "POST"])
@roles_required(*SQL_ROLES)
def sql_console():
    text = request.form.get("sql", "").strip()
    result, error = None, None
    if request.method == "POST":
        first = text.split(None, 1)[0].lower() if text else ""
        if not text:
            error = t("sql_empty")
        elif first not in ("select", "with", "show", "explain", "table", "values"):
            error = t("sql_only_select")
        else:
            try:
                columns, rows, cut = _run(text, None)
                log("sql_console", text[:300])
                if request.form.get("export") in ("csv", "xlsx"):
                    return export(columns, rows, "query", request.form["export"])
                result = dict(columns=columns, rows=rows, cut=cut)
                if not rows:
                    error = t("no_data")
            except psycopg.Error as e:
                msg = str(e).splitlines()[0]
                log("sql_console_failed", f"{text[:200]} -> {msg}", ok=False)
                error = t("sql_error", msg=msg)
    return render_template("sql_console.html", text=text, result=result, error=error)


@bp.route("/<doc_id>")
@login_required
def show(doc_id):
    doc = DOCS_BY_ID.get(doc_id)
    if not doc or doc not in available_docs():
        abort(404 if not doc else 403)
    db = app_db()
    run = "_run" in request.args
    source = request.args if run else {p["name"]: str(_default(p.get("default"))) for p in doc["params"]}
    values, shown, errs = _read_params(doc, source)
    # выпадающие списки для параметров-справочников
    selects = {p["name"]: crud.options_for(db, p["table"], p["col"])
               for p in doc["params"] if p["type"] == "select"}
    result = None
    if run and not errs:
        try:
            columns, rows, cut = _run(doc["sql"], values)
            log("document", doc_id)
            fmt = request.args.get("export")
            if fmt in ("csv", "xlsx"):
                return export(columns, rows, doc_id, fmt)
            total = None
            if doc.get("total") in columns:
                total = sum((r[doc["total"]] or 0) for r in rows)
            result = dict(columns=columns, rows=rows, cut=cut, total=total, total_name=doc.get("total"))
        except psycopg.Error as e:
            log("document_failed", f"{doc_id}: {e}", ok=False)
            result = dict(error=t("sql_error", msg=str(e).splitlines()[0]))
    return render_template("document.html", doc=doc, shown=shown, errs=errs if run else {},
                           selects=selects, result=result, run=run)
