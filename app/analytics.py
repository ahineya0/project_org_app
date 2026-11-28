"""Раздел «Аналитика», дашборды с графиками (Chart.js)."""
from datetime import date, datetime

import psycopg
from flask import Blueprint, render_template, request, jsonify, g

from .audit import log
from .db import app_db
from .docdefs import CAT
from .security import login_required, can, current_dept_id

bp = Blueprint("analytics", __name__, url_prefix="/analytics")

TABS = {"projects": ["director"],
        "staff": ["director", "dept_head", "hr_manager"],
        "equipment": ["director", "chief_engineer"]}

CHARTS = [
    dict(id="cost_by_month", tab="projects", type="bar", link=None, sql="""
        SELECT to_char(date_trunc('month', p.дата_окончания), 'YYYY-MM') AS label, SUM(p.стоимость) AS value
        FROM проект p
        WHERE p.дата_окончания BETWEEN %(date_from)s AND %(date_to)s
        GROUP BY 1 ORDER BY 1"""),
    dict(id="contracts_by_customer", tab="projects", type="doughnut", link="договор", sql="""
        SELECT COALESCE(о.аббревиатура || ' ', '') || о.наименование AS label, SUM(d.суммарная_стоимость) AS value
        FROM договор d JOIN организация о ON о.организация_id = d.организация_id
        WHERE d.дата_заключения BETWEEN %(date_from)s AND %(date_to)s
        GROUP BY 1 ORDER BY 2 DESC LIMIT 8"""),
    dict(id="works_by_month", tab="projects", type="line", link=None, sql="""
        SELECT to_char(date_trunc('month', w.дата), 'YYYY-MM') AS label, SUM(w.стоимость) AS value
        FROM работы w
        WHERE w.дата BETWEEN %(date_from)s AND %(date_to)s
        GROUP BY 1 ORDER BY 1"""),
    dict(id="staff_by_dept", tab="staff", type="bar", link="сотрудник", dept=True, sql="""
        SELECT d.наименование AS label, count(*) AS value
        FROM сотрудник s JOIN отдел d ON d.отдел_id = s.отдел_id
        WHERE (%(dept)s::int IS NULL OR s.отдел_id = %(dept)s::int)
        GROUP BY 1 ORDER BY 1"""),
    dict(id="staff_by_category", tab="staff", type="pie", link=None, dept=True, sql=f"""
        SELECT cat AS label, count(*) AS value
        FROM (SELECT {CAT} AS cat FROM сотрудник s
              WHERE (%(dept)s::int IS NULL OR s.отдел_id = %(dept)s::int)) q
        GROUP BY 1 ORDER BY 1"""),
    dict(id="equipment_work", tab="equipment", type="barh", link=None, sql="""
        SELECT e.наименование AS label, COALESCE(SUM(w.стоимость), 0) AS value
        FROM оборудование e
        LEFT JOIN работа_оборудование we ON we.оборудование_id = e.оборудование_id
        LEFT JOIN работы w ON w.работа_id = we.работа_id
                          AND w.дата BETWEEN %(date_from)s AND %(date_to)s
        GROUP BY e.оборудование_id, e.наименование ORDER BY 2 DESC LIMIT 10"""),
    dict(id="equipment_state", tab="equipment", type="pie", link=None, sql="""
        SELECT CASE WHEN EXISTS (SELECT 1 FROM проект_оборудование po
                                 WHERE po.оборудование_id = e.оборудование_id
                                   AND po.дата_начала_использования <= CURRENT_DATE
                                   AND (po.дата_окончания_использования IS NULL
                                        OR po.дата_окончания_использования >= CURRENT_DATE))
                    THEN 'busy' ELSE 'free' END AS label, count(*) AS value
        FROM оборудование e GROUP BY 1 ORDER BY 1"""),
]

TEXT = {
    "ru": {
        "tabs": {"projects": "Договоры и проекты", "staff": "Кадры", "equipment": "Оборудование"},
        "charts": {
            "cost_by_month": ("Стоимость завершённых проектов по месяцам", "Месяц", "Стоимость, руб.", "Стоимость проектов"),
            "contracts_by_customer": ("Стоимость договоров по заказчикам", "", "", "Стоимость договоров"),
            "works_by_month": ("Динамика стоимости выполненных работ", "Месяц", "Стоимость, руб.", "Стоимость работ"),
            "staff_by_dept": ("Сотрудники по отделам", "Отдел", "Число сотрудников", "Сотрудники"),
            "staff_by_category": ("Состав сотрудников по категориям", "", "", "Сотрудники"),
            "equipment_work": ("Стоимость работ по оборудованию (до 10 единиц)", "Стоимость, руб.", "Оборудование", "Стоимость работ"),
            "equipment_state": ("Оборудование на сегодня", "", "", "Оборудование"),
        },
        "words": {"busy": "Используется в проекте", "free": "Свободно"},
        "cats": {},
        "ui": {"title": "Аналитика", "from": "С даты", "to": "По дату", "apply": "Применить", "auto": "Автообновление (10 с)",
               "updated": "Обновлено", "pdf": "Экспорт в PDF", "png": "PNG", "no_data": "Нет данных за выбранный период",
               "invalid_date": "Проверьте даты начала и окончания периода.",
               "invalid_range": "Выберите дату окончания не раньше даты начала.",
               "load_error": "Не удалось загрузить данные", "hint": "Период влияет на графики финансов и работ. Графики кадров и состояния оборудования показывают текущее состояние. Щелчок по столбцу или сектору открывает связанные записи."},
    },
    "en": {
        "tabs": {"projects": "Contracts and projects", "staff": "Staff", "equipment": "Equipment"},
        "charts": {
            "cost_by_month": ("Cost of completed projects by month", "Month", "Cost, RUB", "Projects cost"),
            "contracts_by_customer": ("Contract value by customer", "", "", "Contract value"),
            "works_by_month": ("Cost of completed work over time", "Month", "Cost, RUB", "Work cost"),
            "staff_by_dept": ("Employees by department", "Department", "Employees", "Employees"),
            "staff_by_category": ("Employees by category", "", "", "Employees"),
            "equipment_work": ("Work cost by equipment (up to 10 items)", "Cost, RUB", "Equipment", "Work cost"),
            "equipment_state": ("Equipment today", "", "", "Equipment"),
        },
        "words": {"busy": "Used in a project", "free": "Available"},
        "cats": {"Конструктор": "Designer", "Инженер": "Engineer", "Техник": "Technician", "Прочий персонал": "Other staff"},
        "ui": {"title": "Analytics", "from": "From", "to": "To", "apply": "Apply", "auto": "Auto-refresh (10 s)",
               "updated": "Updated", "pdf": "Export to PDF", "png": "PNG", "no_data": "No data for the selected period",
               "invalid_date": "Check the start and end dates.",
               "invalid_range": "Choose an end date on or after the start date.",
               "load_error": "Could not load data", "hint": "The period affects finance and work charts. Staff and equipment status charts show the current state. Click a bar or a slice to open the related records."},
    },
}


def _tx():
    return TEXT[g.get("lang", "ru")]


def available_charts():
    """Графики, доступные роли текущего пользователя."""
    role = g.user["роль_код"]
    return [c for c in CHARTS if role == "admin" or role in TABS[c["tab"]]]


def available_tabs():
    labels = _tx()["tabs"]
    role = g.user["роль_код"]
    return [(key, labels[key]) for key, roles in TABS.items()
            if role == "admin" or role in roles]


def _period():
    """Период из параметров запроса (по умолчанию: с начала года до сегодня)."""
    today = date.today()
    try:
        d_from = datetime.strptime(request.args.get("date_from") or date(today.year, 1, 1).isoformat(), "%Y-%m-%d").date()
        d_to = datetime.strptime(request.args.get("date_to") or today.isoformat(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(_tx()["ui"]["invalid_date"])
    if d_from > d_to:
        raise ValueError(_tx()["ui"]["invalid_range"])
    return d_from, d_to


@bp.route("/")
@login_required
def index():
    charts = available_charts()
    if not charts:
        return render_template("error.html", code=403), 403
    tx = _tx()
    today = date.today()
    tabs = available_tabs()
    requested = request.args.get("tab")
    active_tab = requested if requested in dict(tabs) else tabs[0][0]
    specs = []
    for c in charts:
        title, x, y, series = tx["charts"][c["id"]]
        specs.append(dict(id=c["id"], tab=c["tab"], type=c["type"], title=title, x=x, y=y, series=series,
                          link=(f"/t/{c['link']}?q={{label}}" if c["link"] and can(c["link"], "r") else None)))
    return render_template("analytics.html", ui=tx["ui"], tabs=tabs, active_tab=active_tab, charts=specs,
                           date_from=date(today.year, 1, 1).isoformat(), date_to=today.isoformat())


@bp.route("/data")
@login_required
def data():
    """JSON с данными для всех доступных графиков."""
    try:
        d_from, d_to = _period()
    except ValueError as e:
        return jsonify(error=str(e)), 400
    tx = _tx()
    dept = None
    if g.user["роль_код"] == "dept_head":
        dept = current_dept_id()
        dept = dept if dept is not None else -1   # нет отдела: данных нет
    params = {"date_from": d_from, "date_to": d_to, "dept": dept}
    db = app_db()
    result = []
    try:
        for c in available_charts():
            rows = db.execute(c["sql"], params).fetchall()
            labels = []
            for r in rows:
                lab = r["label"]
                lab = tx["words"].get(lab, lab)          # busy / free
                lab = tx["cats"].get(lab, lab)           # категории на английском
                labels.append(lab)
            result.append(dict(id=c["id"], labels=labels, values=[float(r["value"] or 0) for r in rows]))
    except psycopg.Error as e:
        db.rollback()
        log("analytics_failed", str(e).splitlines()[0], ok=False)
        return jsonify(error=str(e).splitlines()[0]), 500
    return jsonify(charts=result, updated=datetime.now().strftime("%H:%M:%S"))
