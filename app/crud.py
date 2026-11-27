"""Универсальные операции над таблицами берутся только из системного каталога БД и заключаются в кавычки, все значения передаются отдельными параметрами (SQL-инъекция невозможна)."""
from datetime import date
from decimal import Decimal, InvalidOperation

from psycopg import errors

from .i18n import t
from .schema import get_meta, label_expr, quote

# Свои значения по умолчанию, где одно "сегодня" или "0" не подходит
CUSTOM_DEFAULTS = {("сотрудник", "дата_рождения"): date(1990, 1, 1)}


def _display_parts(db, table):
    """Для каждой колонки: выражение, которое покажется в таблице. Внешний ключ
    подменяется читаемым названием из связанной таблицы."""
    meta = get_meta(db, table)
    joins, exprs = [], {}
    for i, c in enumerate(meta["columns"]):
        if c["fk"]:
            alias = f"j{i}"
            ref_table, ref_col = c["fk"]
            joins.append(f"LEFT JOIN {quote(ref_table)} AS {alias} "
                         f"ON {alias}.{quote(ref_col)} = b.{quote(c['name'])}")
            exprs[c["name"]] = label_expr(db, ref_table, alias)
        else:
            exprs[c["name"]] = f"b.{quote(c['name'])}"
    return meta, joins, exprs


def list_rows(db, table, q="", sort="", direction="asc", page=1, page_size=15, scope=None):
    """Возвращает (строки, всего, колонки). scope = (колонка, значение) ограничивает строки."""
    meta, joins, exprs = _display_parts(db, table)
    names = [c["name"] for c in meta["columns"]]
    where, params = [], []
    if scope:
        where.append(f"b.{quote(scope[0])} = %s")
        params.append(scope[1])
    if q:
        # поиск идёт по по названиям из справочников
        text = ", ".join(f"({exprs[n]})::text" for n in names)
        where.append(f"concat_ws(' ', {text}) ILIKE %s")
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        params.append(f"%{escaped}%")
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    from_sql = f"FROM {quote(table)} AS b " + " ".join(joins)

    if sort in exprs:
        order = f"{exprs[sort]} {'DESC' if direction == 'desc' else 'ASC'} NULLS LAST, "
    else:
        order = ""
    order += ", ".join(f"b.{quote(k)}" for k in meta["pk"])

    select = [f"{exprs[n]} AS {quote(n)}" for n in names]
    select += [f"b.{quote(k)} AS _pk{i}" for i, k in enumerate(meta["pk"])]

    total = db.execute(f"SELECT count(*) AS n {from_sql} {where_sql}", params).fetchone()["n"]
    rows = db.execute(
        f"SELECT {', '.join(select)} {from_sql} {where_sql} ORDER BY {order} LIMIT %s OFFSET %s",
        params + [page_size, (page - 1) * page_size]).fetchall()
    for r in rows:
        r["_pk"] = [r.pop(f"_pk{i}") for i in range(len(meta["pk"]))]
    return rows, total, meta["columns"]


def get_record(db, table, pk_values, scope=None):
    meta = get_meta(db, table)
    where = [f"{quote(k)} = %s" for k in meta["pk"]]
    params = list(pk_values)
    if scope:
        where.append(f"{quote(scope[0])} = %s")
        params.append(scope[1])
    return db.execute(f"SELECT * FROM {quote(table)} WHERE {' AND '.join(where)}", params).fetchone()


def options_for(db, ref_table, ref_col):
    """Пары (id, название) для выпадающего списка внешнего ключа."""
    label = label_expr(db, ref_table, "j")
    rows = db.execute(f"SELECT j.{quote(ref_col)} AS id, {label} AS label "
                      f"FROM {quote(ref_table)} AS j ORDER BY 2 LIMIT 2000").fetchall()
    return [(r["id"], r["label"]) for r in rows]


def default_for(db, table, col):
    """Значение по умолчанию для формы добавления."""
    if (table, col["name"]) in CUSTOM_DEFAULTS:
        return CUSTOM_DEFAULTS[(table, col["name"])]
    if col["default"] and not col["auto"]:
        try:  # выражение значения по умолчанию берётся из каталога БД, а не от пользователя
            return db.execute(f"SELECT {col['default']} AS v").fetchone()["v"]
        except Exception:
            db.rollback()
    if col["nullable"] or col["fk"] or col["choices"]:
        return None
    if col["type"] == "date":
        return date.today()
    if col["type"] in ("integer", "numeric", "bigint", "smallint"):
        return 0
    return None


def parse_form(meta, form, mode, pk_values=()):
    """Проверка введённых данных. Возвращает (значения, ошибки). mode: 'create' или 'update'. Ошибки: {колонка: текст}."""
    values, errs = {}, {}
    for c in meta["columns"]:
        name = c["name"]
        if c["auto"] and mode == "create":
            continue
        if mode == "update" and name in meta["pk"]:
            continue
        raw = (form.get(name) or "").strip()
        if raw == "":
            if c["nullable"]:
                values[name] = None
            elif c["default"] is not None and mode == "create":
                continue  # пусто, пусть думает БДшка
            else:
                errs[name] = t("err_required")
            continue
        try:
            if c["type"] in ("integer", "bigint", "smallint"):
                values[name] = int(raw)
            elif c["type"] == "numeric":
                values[name] = Decimal(raw.replace(",", "."))
            elif c["type"] == "date":
                values[name] = date.fromisoformat(raw)
            else:
                if c["maxlen"] and len(raw) > c["maxlen"]:
                    errs[name] = t("err_toolong", n=c["maxlen"])
                    continue
                if c["choices"] and raw not in c["choices"]:
                    errs[name] = t("err_choice")
                    continue
                values[name] = raw
        except (ValueError, InvalidOperation):
            errs[name] = t("err_format")
    return values, errs


def insert_row(db, table, values):
    cols = ", ".join(quote(k) for k in values)
    marks = ", ".join(["%s"] * len(values))
    if values:
        db.execute(f"INSERT INTO {quote(table)} ({cols}) VALUES ({marks})", list(values.values()))
    else:
        db.execute(f"INSERT INTO {quote(table)} DEFAULT VALUES")


def update_row(db, table, meta, pk_values, values):
    sets = ", ".join(f"{quote(k)} = %s" for k in values)
    where = " AND ".join(f"{quote(k)} = %s" for k in meta["pk"])
    db.execute(f"UPDATE {quote(table)} SET {sets} WHERE {where}", list(values.values()) + list(pk_values))


def delete_row(db, table, meta, pk_values):
    where = " AND ".join(f"{quote(k)} = %s" for k in meta["pk"])
    db.execute(f"DELETE FROM {quote(table)} WHERE {where}", list(pk_values))


def explain_db_error(e, action):
    """Переводит ошибку PostgreSQL на человеческий язык."""
    diag = getattr(e, "diag", None)
    if isinstance(e, errors.UniqueViolation):
        return t("db_unique")
    if isinstance(e, errors.ForeignKeyViolation):
        if diag and diag.constraint_name == "fk_отдел_начальник":
            return t("db_head_wrong_dept")
        return t("db_fk_delete") if action == "delete" else t("db_fk")
    if isinstance(e, errors.ExclusionViolation):
        return t("db_exclusion")
    if isinstance(e, errors.RaiseException):
        return diag.message_primary if diag else t("db_other", msg=str(e))
    if isinstance(e, errors.CheckViolation):
        return t("db_check", name=(diag.constraint_name if diag else ""))
    if isinstance(e, errors.NotNullViolation):
        return t("db_notnull", name=(diag.column_name if diag else ""))
    if isinstance(e, errors.StringDataRightTruncation):
        return t("err_toolong", n="")
    if isinstance(e, (errors.InvalidTextRepresentation, errors.NumericValueOutOfRange,
                      errors.InvalidDatetimeFormat, errors.DatatypeMismatch)):
        return t("err_format")
    return t("db_other", msg=str(e).splitlines()[0])
