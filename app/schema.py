"""Чтение структуры основной БД из системных таблиц PostgreSQL.
Благодаря этому один и тот же код работает со всеми таблицами: колонки, первичные и
внешние ключи определяются автоматически, а не прописываются руками для каждой таблицы."""
from .permissions import REFERENCE_TABLES

_cache = {}

# Порядок таблиц в меню "Данные"; неизвестные новые таблицы добавятся в конец
DATA_ORDER = ["отдел", "сотрудник", "конструктор", "инженер", "техник", "трудовая_книжка",
              "организация", "договор", "проект", "договор_проект", "группа",
              "сотрудник_группа", "оборудование", "проект_оборудование",
              "техник_оборудование", "работы", "работа_оборудование"]

# Как показывать запись другой таблицы вместо её id. {a} - псевдоним таблицы в запросе.
# Если таблицы здесь нет, берётся первая текстовая колонка (название, наименование).
_FIO = "{a}.фамилия || ' ' || {a}.имя || COALESCE(' ' || {a}.отчество, '')"
_FIO_VIA_EMPLOYEE = ("(SELECT s.фамилия || ' ' || s.имя || COALESCE(' ' || s.отчество, '') "
                     "FROM сотрудник s WHERE s.сотрудник_id = {a}.сотрудник_id)")
LABELS = {
    "сотрудник": _FIO,
    "конструктор": _FIO_VIA_EMPLOYEE,
    "техник": _FIO_VIA_EMPLOYEE,
    "инженер": _FIO_VIA_EMPLOYEE,
    "договор": "'№' || {a}.договор_id || ' от ' || to_char({a}.дата_заключения, 'DD.MM.YYYY')",
    "группа": "'Группа №' || {a}.группа_id",
    "трудовая_книжка": "'Запись №' || {a}.запись_id",
    "организация": "COALESCE({a}.аббревиатура || ' ', '') || {a}.наименование",
}

# Колонки, где разрешены только фиксированные значения (кроме enum, они находятся сами)
CHOICES = {("сотрудник", "пол"): ["М", "Ж"]}


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def list_tables(db):
    if "tables" not in _cache:
        rows = db.execute(
            """SELECT table_name FROM information_schema.tables
               WHERE table_schema = 'public' AND table_type = 'BASE TABLE'""").fetchall()
        names = {r["table_name"] for r in rows}
        ordered = [t for t in REFERENCE_TABLES if t in names]
        ordered += [t for t in DATA_ORDER if t in names]
        ordered += sorted(names - set(ordered))
        _cache["tables"] = ordered
    return _cache["tables"]


def get_meta(db, table):
    """Описание таблицы: колонки, первичный ключ, внешние ключи, значения enum."""
    if table in _cache:
        return _cache[table]
    cols = db.execute(
        """SELECT column_name, data_type, udt_name, is_nullable, column_default,
                  character_maximum_length
           FROM information_schema.columns
           WHERE table_schema = 'public' AND table_name = %s
           ORDER BY ordinal_position""", (table,)).fetchall()
    pk = [r["column_name"] for r in db.execute(
        """SELECT kcu.column_name
           FROM information_schema.table_constraints tc
           JOIN information_schema.key_column_usage kcu
             ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
           WHERE tc.table_schema = 'public' AND tc.table_name = %s
             AND tc.constraint_type = 'PRIMARY KEY'
           ORDER BY kcu.ordinal_position""", (table,)).fetchall()]
    fks = {r["column_name"]: (r["ref_table"], r["ref_col"]) for r in db.execute(
        """SELECT kcu.column_name, ccu.table_name AS ref_table, ccu.column_name AS ref_col
           FROM information_schema.table_constraints tc
           JOIN information_schema.key_column_usage kcu
             ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
           JOIN information_schema.constraint_column_usage ccu
             ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
           WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
             AND tc.table_name = %s""", (table,)).fetchall()}
    columns = []
    for c in cols:
        enum = None
        if c["data_type"] == "USER-DEFINED":
            enum = [r["enumlabel"] for r in db.execute(
                """SELECT e.enumlabel FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid
                   WHERE t.typname = %s ORDER BY e.enumsortorder""", (c["udt_name"],)).fetchall()]
        choices = CHOICES.get((table, c["column_name"]))
        columns.append({
            "name": c["column_name"],
            "type": c["data_type"],
            "nullable": c["is_nullable"] == "YES",
            "default": c["column_default"],
            "auto": bool(c["column_default"]) and "nextval" in c["column_default"],
            "maxlen": c["character_maximum_length"],
            "fk": fks.get(c["column_name"]),
            "choices": enum or choices,
        })
    _cache[table] = {"columns": columns, "pk": pk}
    return _cache[table]


def label_expr(db, table, alias):
    """SQL-выражение, дающее читаемое название записи таблицы (вместо её id)."""
    tpl = LABELS.get(table)
    if tpl is None:
        meta = get_meta(db, table)
        for c in meta["columns"]:
            if (c["name"] not in meta["pk"] and not c["fk"]
                    and c["type"] in ("character varying", "character", "text")):
                tpl = "{a}." + quote(c["name"])
                break
        else:
            tpl = "{a}." + quote(meta["pk"][0]) + "::text"
    return tpl.format(a=alias)
