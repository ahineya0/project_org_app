"""Сквозная проверка приложения через тестовый клиент Flask (браузер не нужен)."""
import re
from uuid import uuid4
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app
from app.docdefs import DOCS
from app.config import PAGE_SIZE
from app.documents import ROW_LIMIT
from flask import template_rendered

app = create_app()
passed, failed = 0, []


def check(name, cond, info=""):
    global passed
    if cond:
        passed += 1
    else:
        failed.append(f"{name} {info}")


def token(client, url="/login"):
    html = client.get(url).get_data(as_text=True)
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def login(login_name, password):
    c = app.test_client()
    r = c.post("/login", data={"login": login_name, "password": password, "csrf_token": token(c)})
    return c, r


def post(c, url, data, page=None):
    data = dict(data, csrf_token=token(c, page or "/"))
    return c.post(url, data=data)


# аутентификация
c = app.test_client()
r = c.post("/login", data={"login": "", "password": "", "csrf_token": token(c)})
check("пустые поля", "Заполните все поля" in r.get_data(as_text=True))
r = c.post("/login", data={"login": "admin", "password": "bad", "csrf_token": token(c)})
check("неверный пароль", "Неверный логин или пароль" in r.get_data(as_text=True))
r = c.post("/login", data={"login": "nobody", "password": "x", "csrf_token": token(c)})
check("неверный логин", "Неверный логин или пароль" in r.get_data(as_text=True))
r = c.post("/login", data={"login": "admin", "password": "admin123"})
check("POST без CSRF отклоняется", r.status_code == 400)
check("без входа редирект", app.test_client().get("/t/сотрудник").status_code == 302)

clients = {}
for name in ("admin", "director", "head", "hr", "engineer"):
    cl, r = login(name, name + "123")
    check(f"вход {name}", r.status_code == 302, r.status_code)
    clients[name] = cl

# админ: все таблицы, сортировка, поиск
admin = clients["admin"]
from app.schema import list_tables, get_meta
from app.db import app_db, auth_db
with app.app_context():
    tables = list_tables(app_db())
    metas = {t: get_meta(app_db(), t) for t in tables}
for t in tables:
    r = admin.get(f"/t/{t}")
    check(f"список {t}", r.status_code == 200, r.status_code)
    for col in metas[t]["columns"]:
        for d in ("asc", "desc"):
            rr = admin.get(f"/t/{t}?sort={col['name']}&dir={d}")
            check(f"сортировка {t}.{col['name']} {d}", rr.status_code == 200, rr.status_code)
    rr = admin.get(f"/t/{t}?q=а%25_")
    check(f"поиск {t}", rr.status_code == 200, rr.status_code)
check("sort по чужому имени не ломает", admin.get("/t/сотрудник?sort=1;DROP TABLE x").status_code == 200)
check("FK заменены названиями", "Новосибирск" in admin.get("/t/сотрудник").get_data(as_text=True))
check("несуществующая таблица", admin.get("/t/nope").status_code == 404)

# CRUD сотрудника: ошибки валидации
page = "/t/сотрудник/new"
r = post(admin, page, {"фамилия": "", "имя": "Т", "пол": "М", "дата_рождения": "не дата", "трудовой_стаж": "abc", "отдел_id": ""}, page)
html = r.get_data(as_text=True)
check("валидация: обязательное", "Обязательное поле" in html)
check("валидация: формат", "Неверный формат" in html)
r = post(admin, page, {"фамилия": "Тест", "имя": "Т", "пол": "М", "дата_рождения": "2020-01-01", "трудовой_стаж": "1", "отдел_id": "1", "заработная_плата": "50000"}, page)
check("CHECK-ограничение даётся человеческим текстом", "нарушает ограничение" in r.get_data(as_text=True))
surname = "Тестов" + uuid4().hex[:10]
r = post(admin, page, {"фамилия": surname, "имя": "Т", "пол": "М", "дата_рождения": "1990-01-01", "трудовой_стаж": "1", "отдел_id": "1", "заработная_плата": "50000"}, page)
check("создание", r.status_code == 302, r.status_code)
html = admin.get("/t/сотрудник", query_string={"q": surname}).get_data(as_text=True)
m = re.search(r'href="(/t/%D1%81[^"]*edit[^"]*)"', html) or re.search(r'href="([^"]*/edit\?[^"]*)"', html)
check("строка появилась", m is not None)
if not m or r.status_code != 302:
    sys.exit("CRUD сотрудника: нет созданной записи для редактирования.\n" + "\n".join(failed))
edit_url = m.group(1).replace("&amp;", "&")
check("форма изменения", admin.get(edit_url).status_code == 200)
r = post(admin, edit_url, {"фамилия": surname + "а", "имя": "Т", "пол": "Ж", "дата_рождения": "1990-01-01", "трудовой_стаж": "2", "отдел_id": "1", "заработная_плата": "50000"}, edit_url)
check("изменение", r.status_code == 302, r.status_code)
check("изменено", surname + "а" in admin.get("/t/сотрудник", query_string={"q": surname + "а"}).get_data(as_text=True))
pk = re.search(r"pk0=(\d+)", edit_url).group(1)
r = post(admin, "/t/сотрудник/delete", {"pk0": pk}, "/t/сотрудник")
check("удаление", r.status_code == 302)
check("удалено", "Данных нет" in admin.get("/t/сотрудник", query_string={"q": surname + "а"}).get_data(as_text=True))
r = admin.post("/t/сотрудник/delete", data={"pk0": "1", "csrf_token": token(admin, "/t/сотрудник")}, follow_redirects=True)
check("удаление используемой записи", "используется" in r.get_data(as_text=True))
# значения по умолчанию
html = admin.get("/t/сотрудник/new").get_data(as_text=True)
check("значения по умолчанию", 'value="1990-01-01"' in html and 'name="трудовой_стаж" value="0"' in html)
# составной ключ и enum
check("форма трудовой книжки", "приём" in admin.get("/t/трудовая_книжка/new").get_data(as_text=True))
r = post(admin, "/t/трудовая_книжка/new", {"сотрудник_id": "1", "тип_записи": "приём", "дата_записи": "2026-01-01", "причина_прекращения": "зря",
                                           "основание_вид_документа": "Приказ", "основание_номер": "1", "основание_дата": "2026-01-01"}, "/t/трудовая_книжка/new")
check("CHECK причина только при увольнении", "нарушает ограничение" in r.get_data(as_text=True))
# Проверяем данные, переданные маршрутом в фактически отрисованный шаблон.
def rendered_page(client, url, template_name, **params):
    pages = []

    def capture(sender, template, context, **extra):
        pages.append((template.name, context))

    with template_rendered.connected_to(capture, app):
        response = client.get(url, query_string=params)
    if response.status_code == 200 and pages and pages[-1][0] == template_name:
        return pages[-1][1]
    return {}


with app.app_context():
    db = app_db()
    link = db.execute("""SELECT сотрудник_id, группа_id, дата_включения FROM сотрудник_группа
                         ORDER BY сотрудник_id, группа_id, дата_включения LIMIT 1""").fetchone()
    head = auth_db().execute("SELECT сотрудник_id FROM пользователь WHERE логин = 'head'").fetchone()
    staff = db.execute("""SELECT сотрудник_id FROM сотрудник WHERE отдел_id =
                          (SELECT отдел_id FROM сотрудник WHERE сотрудник_id = %s)
                          ORDER BY сотрудник_id""", (head["сотрудник_id"] if head else None,)).fetchall()
    staff_ids = [row["сотрудник_id"] for row in staff]
    project_ids = {row["проект_id"] for row in db.execute(
        """SELECT проект_id FROM проект WHERE дата_начала <= DATE '2026-12-31'
           AND (дата_окончания IS NULL OR дата_окончания >= DATE '2026-01-01')""").fetchall()}

keys = [link[k] for k in metas["сотрудник_группа"]["pk"]] if link else []
form = rendered_page(admin, "/t/сотрудник_группа/edit", "table_form.html",
                     **{f"pk{i}": value for i, value in enumerate(keys)}) if keys else {}
check("правка связки", bool(keys) and form.get("pk") == list(map(str, keys)),
      "ожидалась форма существующей записи сотрудник_группа")

check("нет правки у чистой связки", "/t/договор_проект/edit" not in admin.get("/t/договор_проект").get_data(as_text=True))

# права ролей
check("hr: договор запрещён", clients["hr"].get("/t/договор").status_code == 403)
check("hr: сотрудники доступны", clients["hr"].get("/t/сотрудник").status_code == 200)
check("hr: нельзя менять оборудование", clients["hr"].get("/t/оборудование/new").status_code == 403)
check("engineer: оборудование CRUD", clients["engineer"].get("/t/оборудование/new").status_code == 200)
check("engineer: сотрудники запрещены", clients["engineer"].get("/t/сотрудник").status_code == 403)
check("director: только чтение сотрудников", clients["director"].get("/t/сотрудник/new").status_code == 403)
check("director: договор CRUD", clients["director"].get("/t/договор/new").status_code == 200)
check("hr: удаление без права", post(clients["hr"], "/t/договор/delete", {"pk0": "1"}, "/t/сотрудник").status_code == 403)
check("не админ: нет журнала", clients["director"].get("/admin/log").status_code == 403)
check("админ: журнал", admin.get("/admin/log").status_code == 200)
check("админ: пользователи", admin.get("/admin/users").status_code == 200)
listing = rendered_page(clients["head"], "/t/сотрудник", "table_list.html")
check("начальник видит свой отдел",
      bool(staff_ids) and listing.get("total") == len(staff_ids)
      and [row["_pk"][0] for row in listing.get("rows", [])] == staff_ids[:PAGE_SIZE])

menu = clients["engineer"].get("/").get_data(as_text=True)
check("меню адаптивно", "Администрирование" not in menu and "Договор" not in menu)

# документы
for name in ("admin",):
    for d in DOCS:
        params = {"_run": 1, "date_from": "2026-01-01", "date_to": "2026-12-31", "on_date": "2026-04-01",
                  "contract": "1", "project": "1"}
        r = admin.get(f"/documents/{d['id']}", query_string=params)
        html = r.get_data(as_text=True)
        check(f"документ {d['id']}", r.status_code == 200 and "Ошибка запроса" not in html, html[html.find("Ошибка") : html.find("Ошибка") + 200])
        for fmt in ("csv", "xlsx"):
            rr = admin.get(f"/documents/{d['id']}", query_string=dict(params, export=fmt))
            check(f"экспорт {d['id']} {fmt}", rr.status_code == 200 and rr.mimetype != "text/html", rr.status_code)
check("документ: пустая обязательная дата", "Обязательное поле" in admin.get("/documents/projects_period?_run=1").get_data(as_text=True))
period = rendered_page(admin, "/documents/projects_period", "document.html",
                       _run=1, date_from="2026-01-01", date_to="2026-12-31")
period_result = period.get("result") or {}
shown_projects = {row["№"] for row in period_result.get("rows", []) if row["Тип"] == "Проект"}
check("документ: данные есть", bool(project_ids) and shown_projects == project_ids)

check("engineer: чужой документ запрещён", clients["engineer"].get("/documents/staff").status_code == 403)
report = rendered_page(clients["head"], "/documents/staff", "document.html", _run=1)
staff_rows = (report.get("result") or {}).get("rows", [])
shown_staff = {row["№"] for row in staff_rows}
check("head: документ состава", bool(staff_ids) and shown_staff <= set(staff_ids)
      and len(shown_staff) == min(len(staff_ids), ROW_LIMIT))


# ручной SQL
def sql(cl, text, **extra):
    return cl.post("/documents/sql", data=dict({"sql": text, "csrf_token": token(cl, "/documents/sql")}, **extra))
check("SQL: select", "Иванов" in sql(admin, "SELECT * FROM сотрудник").get_data(as_text=True))
check("SQL: пустой", "Введите запрос" in sql(admin, "").get_data(as_text=True))
check("SQL: синтаксис", "Ошибка запроса" in sql(admin, "SELECT FROM WHERE").get_data(as_text=True))
check("SQL: delete запрещён", "только запросы на чтение" in sql(admin, "DELETE FROM сотрудник").get_data(as_text=True))
check("SQL: обход через WITH режется read-only", "Ошибка запроса" in sql(admin, "WITH x AS (DELETE FROM город RETURNING 1) SELECT * FROM x").get_data(as_text=True))
check("SQL: символ % в тексте", sql(admin, "SELECT 'a%b' AS x").status_code == 200)
check("SQL: экспорт", sql(admin, "SELECT 1 AS a", export="csv").mimetype.startswith("text/csv"))
check("SQL: нет прав у hr", clients["hr"].get("/documents/sql").status_code == 403)
with app.app_context():
    check("данные не пострадали", app_db().execute("SELECT count(*) AS n FROM город").fetchone()["n"] >= 2)

# настройки и смена пароля
r = post(admin, "/settings", {"lang": "en", "theme": "dark", "font_size": "18", "colorblind": "on"}, "/settings")
check("настройки сохранены", r.status_code == 302)
html = admin.get("/").get_data(as_text=True)
check("тема/язык/шрифт/дальтонизм применены", 'data-bs-theme="dark"' in html and "font-size: 18px" in html and 'data-cb="1"' in html and "Welcome" in html)
check("английские названия таблиц", "Employees" in html)
post(admin, "/settings", {"lang": "ru", "theme": "light", "font_size": "16"}, "/settings")
pw = "/password"
check("пароль: пустые", "Заполните" in post(admin, pw, {"old": "", "new": "", "repeat": ""}, pw).get_data(as_text=True))
check("пароль: неверный старый", "неверно" in post(admin, pw, {"old": "zzz", "new": "abcdef", "repeat": "abcdef"}, pw).get_data(as_text=True))
check("пароль: не совпали", "не совпадают" in post(admin, pw, {"old": "admin123", "new": "abcdef", "repeat": "abcdeg"}, pw).get_data(as_text=True))
check("пароль: короткий", "от 6" in post(admin, pw, {"old": "admin123", "new": "abc", "repeat": "abc"}, pw).get_data(as_text=True))
r = post(admin, pw, {"old": "admin123", "new": "newpass1", "repeat": "newpass1"}, pw)
check("пароль: смена", r.status_code == 302)
check("вход по новому паролю", login("admin", "newpass1")[1].status_code == 302)
check("старый пароль не работает", login("admin", "admin123")[1].status_code == 200)
cl, _ = login("admin", "newpass1")
post(cl, pw, {"old": "newpass1", "new": "admin123", "repeat": "admin123"}, pw)

# выход
r = post(admin, "/logout", {})
check("выход", r.status_code == 302 and app.test_client().get("/").status_code == 302)
check("после выхода доступ закрыт", admin.get("/t/сотрудник").status_code == 302)

# хеш в БД
with app.app_context():
    from app.db import auth_db
    h = auth_db().execute("SELECT пароль_хеш FROM пользователь WHERE логин='admin'").fetchone()["пароль_хеш"]
    check("пароль хранится как bcrypt-хеш", h.startswith("$2") and "admin123" not in h)
    n = auth_db().execute("SELECT count(*) AS n FROM журнал").fetchone()["n"]
    check("журнал ведётся", n > 20, n)

print(f"Пройдено проверок: {passed}")
if failed:
    print("ПРОВАЛЕНО:")
    for f in failed:
        print(" -", f)
    sys.exit(1)
print("Всё в порядке")
