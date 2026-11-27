"""Работа с таблицами: просмотр, добавление, изменение, удаление, поиск, сортировка."""
import psycopg
from flask import (Blueprint, render_template, request, redirect, url_for, flash, abort, g)

from . import crud
from .audit import log
from .config import PAGE_SIZE
from .db import app_db
from .i18n import t
from .permissions import DEPT_SCOPE
from .schema import list_tables, get_meta
from .security import login_required, require, can, current_dept_id

bp = Blueprint("tables", __name__, url_prefix="/t")


def _check_table(table):
    if table not in list_tables(app_db()):
        abort(404)


def _scope(table):
    """Начальник отдела видит в некоторых таблицах только строки своего отдела."""
    if g.user["роль_код"] == "dept_head" and table in DEPT_SCOPE:
        return (DEPT_SCOPE[table], current_dept_id())
    return None


def _pk_values(meta, source):
    vals = []
    for i in range(len(meta["pk"])):
        v = source.get(f"pk{i}")
        if v is None:
            abort(400)
        vals.append(v)
    return vals


def _editable(meta):
    return any(c["name"] not in meta["pk"] for c in meta["columns"])


@bp.route("/<table>")
@login_required
def list_view(table):
    _check_table(table)
    require(table, "r")
    db = app_db()
    q = request.args.get("q", "").strip()
    sort = request.args.get("sort", "")
    direction = request.args.get("dir", "asc")
    page = max(request.args.get("page", 1, type=int), 1)
    rows, total, columns = crud.list_rows(db, table, q, sort, direction, page, PAGE_SIZE, _scope(table))
    meta = get_meta(db, table)
    for r in rows:  # ссылка на изменение записи (ключ передаётся как pk0, pk1, ...)
        r["_edit"] = url_for("tables.edit", table=table, **{f"pk{i}": v for i, v in enumerate(r["_pk"])})
    pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    return render_template("table_list.html", table=table, rows=rows, columns=columns, total=total,
                           q=q, sort=sort, direction=direction, page=page, pages=pages,
                           editable=_editable(meta),
                           can_c=can(table, "c"), can_u=can(table, "u"), can_d=can(table, "d"))


def _fields(db, table, meta, mode, raw, errs):
    """Список полей формы. raw: словарь строк, показанных в полях."""
    fields = []
    for c in meta["columns"]:
        if c["auto"] and mode == "create":
            continue
        f = {"name": c["name"], "required": not c["nullable"], "maxlen": c["maxlen"],
             "readonly": mode == "update" and c["name"] in meta["pk"],
             "value": raw.get(c["name"], ""), "error": errs.get(c["name"]),
             "kind": "text", "options": None, "is_fk": bool(c["fk"])}
        if c["fk"]:
            f["kind"], f["options"] = "select", crud.options_for(db, *c["fk"])
        elif c["choices"]:
            f["kind"], f["options"] = "select", [(v, v) for v in c["choices"]]
        elif c["type"] == "date":
            f["kind"] = "date"
        elif c["type"] in ("integer", "bigint", "smallint"):
            f["kind"] = "number"
        elif c["type"] == "numeric":
            f["kind"] = "decimal"
        fields.append(f)
    return fields


def _raw_from_record(rec):
    return {k: ("" if v is None else str(v)) for k, v in rec.items()}


@bp.route("/<table>/new", methods=["GET", "POST"])
@login_required
def create(table):
    _check_table(table)
    require(table, "c")
    db = app_db()
    meta = get_meta(db, table)
    errs, raw = {}, {}
    if request.method == "POST":
        raw = request.form.to_dict()
        values, errs = crud.parse_form(meta, request.form, "create")
        if not errs:
            try:
                crud.insert_row(db, table, values)
                db.commit()
                log("insert", table)
                flash(t("created"), "success")
                return redirect(url_for("tables.list_view", table=table))
            except psycopg.Error as e:
                db.rollback()
                msg = crud.explain_db_error(e, "create")
                log("insert_failed", f"{table}: {msg}", ok=False)
                flash(msg, "danger")
    else:
        # значения по умолчанию в форме добавления
        for c in meta["columns"]:
            if not c["auto"]:
                v = crud.default_for(db, table, c)
                raw[c["name"]] = "" if v is None else str(v)
    return render_template("table_form.html", table=table, mode="create", fields=_fields(db, table, meta, "create", raw, errs), pk=[])


@bp.route("/<table>/edit", methods=["GET", "POST"])
@login_required
def edit(table):
    _check_table(table)
    require(table, "u")
    db = app_db()
    meta = get_meta(db, table)
    pk = _pk_values(meta, request.values)
    rec = crud.get_record(db, table, pk, _scope(table))
    if not rec:
        abort(404)
    errs, raw = {}, _raw_from_record(rec)
    if request.method == "POST":
        raw.update(request.form.to_dict())
        values, errs = crud.parse_form(meta, request.form, "update", pk)
        if not errs and values:
            try:
                crud.update_row(db, table, meta, pk, values)
                db.commit()
                log("update", f"{table} {pk}")
                flash(t("updated"), "success")
                return redirect(url_for("tables.list_view", table=table))
            except psycopg.Error as e:
                db.rollback()
                msg = crud.explain_db_error(e, "update")
                log("update_failed", f"{table} {pk}: {msg}", ok=False)
                flash(msg, "danger")
    return render_template("table_form.html", table=table, mode="update",
                           fields=_fields(db, table, meta, "update", raw, errs), pk=pk)


@bp.route("/<table>/delete", methods=["POST"])
@login_required
def delete(table):
    _check_table(table)
    require(table, "d")
    db = app_db()
    meta = get_meta(db, table)
    pk = _pk_values(meta, request.form)
    try:
        crud.delete_row(db, table, meta, pk)
        db.commit()
        log("delete", f"{table} {pk}")
        flash(t("deleted"), "success")
    except psycopg.Error as e:
        db.rollback()
        msg = crud.explain_db_error(e, "delete")
        log("delete_failed", f"{table} {pk}: {msg}", ok=False)
        flash(msg, "danger")
    return redirect(url_for("tables.list_view", table=table))
