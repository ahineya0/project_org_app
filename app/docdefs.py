"""Готовые выходные документы (запросы из задания). Параметры в SQL передаются через
%(имя)s, то есть как значения, а не подстановкой в текст запроса.
Служебный параметр _dept подставляется автоматически: для начальника отдела это его отдел."""

# Категория сотрудника по тому, в какой таблице-подтипе он числится
CAT = ("(CASE WHEN EXISTS (SELECT 1 FROM конструктор x WHERE x.сотрудник_id = s.сотрудник_id) THEN 'Конструктор' "
       "WHEN EXISTS (SELECT 1 FROM инженер x WHERE x.сотрудник_id = s.сотрудник_id) THEN 'Инженер' "
       "WHEN EXISTS (SELECT 1 FROM техник x WHERE x.сотрудник_id = s.сотрудник_id) THEN 'Техник' "
       "ELSE 'Прочий персонал' END)")
FIO = "s.фамилия || ' ' || s.имя || COALESCE(' ' || s.отчество, '')"
AGE = "date_part('year', age(s.дата_рождения))::int"
ORG = "COALESCE(о.аббревиатура || ' ', '') || о.наименование"
CATEGORIES = ["Конструктор", "Инженер", "Техник", "Прочий персонал"]

# Описание параметров: тип date / int / select / choice
P_FROM = dict(name="date_from", type="date", label="p_from", required=True, default="year_start")
P_TO = dict(name="date_to", type="date", label="p_to", required=True, default="today")
P_CATEGORY = dict(name="category", type="choice", label="p_category", choices=CATEGORIES)
P_CONTRACT = dict(name="contract", type="select", label="p_contract", table="договор", col="договор_id")
P_PROJECT = dict(name="project", type="select", label="p_project", table="проект", col="проект_id")


def _req(p):
    return dict(p, required=True)


DOCS = [
    dict(id="staff", ru="Состав отдела / организации", en="Staff of a department / organization",
         roles=["director", "dept_head", "hr_manager"],
         params=[dict(name="dept", type="select", label="p_dept", table="отдел", col="отдел_id"),
                 P_CATEGORY,
                 dict(name="age_from", type="int", label="p_age_from"),
                 dict(name="age_to", type="int", label="p_age_to")],
         sql=f"""SELECT s.сотрудник_id AS "№", {FIO} AS "ФИО", d.наименование AS "Отдел",
                        {CAT} AS "Категория", {AGE} AS "Возраст"
                 FROM сотрудник s JOIN отдел d ON d.отдел_id = s.отдел_id
                 WHERE (%(_dept)s::int IS NULL OR s.отдел_id = %(_dept)s::int)
                   AND (%(dept)s::int IS NULL OR s.отдел_id = %(dept)s::int)
                   AND (%(category)s::text IS NULL OR {CAT} = %(category)s::text)
                   AND (%(age_from)s::int IS NULL OR {AGE} >= %(age_from)s::int)
                   AND (%(age_to)s::int IS NULL OR {AGE} <= %(age_to)s::int)
                 ORDER BY 3, 2"""),

    dict(id="heads", ru="Перечень руководителей отделов", en="List of department heads",
         roles=["director", "dept_head", "hr_manager"], params=[],
         sql=f"""SELECT d.наименование AS "Отдел", {FIO} AS "Начальник", {AGE} AS "Возраст",
                        s.трудовой_стаж AS "Стаж"
                 FROM отдел d LEFT JOIN сотрудник s ON s.сотрудник_id = d.начальник_id
                 ORDER BY 1"""),

    dict(id="projects_period", ru="Договоры и проекты, выполняемые в период",
         en="Contracts and projects in progress during a period", roles=["director"],
         params=[P_FROM, P_TO],
         sql=f"""SELECT 'Проект' AS "Тип", p.проект_id AS "№", p.наименование AS "Название",
                        p.дата_начала AS "Начало", p.дата_окончания AS "Окончание"
                 FROM проект p
                 WHERE p.дата_начала <= %(date_to)s::date
                   AND (p.дата_окончания IS NULL OR p.дата_окончания >= %(date_from)s::date)
                 UNION ALL
                 SELECT 'Договор', d.договор_id, {ORG}, d.дата_заключения, NULL::date
                 FROM договор d JOIN организация о ON о.организация_id = d.организация_id
                 WHERE EXISTS (SELECT 1 FROM договор_проект dp JOIN проект p ON p.проект_id = dp.проект_id
                               WHERE dp.договор_id = d.договор_id
                                 AND p.дата_начала <= %(date_to)s::date
                                 AND (p.дата_окончания IS NULL OR p.дата_окончания >= %(date_from)s::date))
                 ORDER BY 1 DESC, 2"""),

    dict(id="contract_projects", ru="Проекты указанного договора", en="Projects of a contract",
         roles=["director"], params=[_req(P_CONTRACT)],
         sql="""SELECT p.проект_id AS "№", p.наименование AS "Проект", p.дата_начала AS "Начало",
                       p.дата_окончания AS "Окончание", p.стоимость AS "Стоимость"
                FROM договор_проект dp JOIN проект p ON p.проект_id = dp.проект_id
                WHERE dp.договор_id = %(contract)s::int ORDER BY 3"""),

    dict(id="project_contracts", ru="Договоры, поддерживаемые указанным проектом",
         en="Contracts supported by a project", roles=["director"], params=[_req(P_PROJECT)],
         sql=f"""SELECT d.договор_id AS "№", {ORG} AS "Заказчик", d.дата_заключения AS "Заключён",
                        d.суммарная_стоимость AS "Стоимость договора"
                 FROM договор_проект dp JOIN договор d ON d.договор_id = dp.договор_id
                 JOIN организация о ON о.организация_id = d.организация_id
                 WHERE dp.проект_id = %(project)s::int ORDER BY 3"""),

    dict(id="equipment_distribution", ru="Распределение оборудования на дату",
         en="Equipment distribution on a date", roles=["director", "chief_engineer", "dept_head"],
         params=[dict(name="on_date", type="date", label="p_date", required=True, default="today")],
         sql="""SELECT e.оборудование_id AS "№", e.наименование AS "Оборудование",
                       COALESCE(o.наименование, 'Коллективная собственность') AS "Приписано к отделу",
                       COALESCE(pr.наименование, 'Не используется') AS "Используется в проекте"
                FROM оборудование e
                LEFT JOIN отдел o ON o.отдел_id = e.отдел_id
                LEFT JOIN LATERAL (
                    SELECT p.наименование FROM проект_оборудование po
                    JOIN проект p ON p.проект_id = po.проект_id
                    WHERE po.оборудование_id = e.оборудование_id
                      AND po.дата_начала_использования <= %(on_date)s::date
                      AND (po.дата_окончания_использования IS NULL
                           OR po.дата_окончания_использования >= %(on_date)s::date)
                    LIMIT 1) pr ON true
                WHERE (%(_dept)s::int IS NULL OR e.отдел_id = %(_dept)s::int)
                ORDER BY 2"""),

    dict(id="equipment_usage", ru="Использование оборудования проектами (договорами)",
         en="Equipment used by projects (contracts)", roles=["director", "chief_engineer"],
         params=[P_PROJECT, P_CONTRACT],
         sql="""SELECT p.наименование AS "Проект", e.наименование AS "Оборудование",
                       po.дата_начала_использования AS "С", po.дата_окончания_использования AS "По"
                FROM проект_оборудование po
                JOIN проект p ON p.проект_id = po.проект_id
                JOIN оборудование e ON e.оборудование_id = po.оборудование_id
                WHERE (%(project)s::int IS NULL OR po.проект_id = %(project)s::int)
                  AND (%(contract)s::int IS NULL OR EXISTS (
                        SELECT 1 FROM договор_проект dp
                        WHERE dp.проект_id = po.проект_id AND dp.договор_id = %(contract)s::int))
                ORDER BY 1, 3"""),

    dict(id="employee_participation", ru="Участие сотрудников в проектах (договорах) за период",
         en="Employee participation in projects (contracts)", roles=["director", "hr_manager"],
         params=[dict(name="employee", type="select", label="p_employee", table="сотрудник", col="сотрудник_id"),
                 P_CATEGORY, P_FROM, P_TO],
         sql=f"""SELECT {FIO} AS "Сотрудник", {CAT} AS "Категория",
                        COALESCE('Проект: ' || p.наименование, 'Договор №' || g.договор_id) AS "Участие",
                        sg.дата_включения AS "С", sg.дата_исключения AS "По"
                 FROM сотрудник_группа sg
                 JOIN сотрудник s ON s.сотрудник_id = sg.сотрудник_id
                 JOIN группа g ON g.группа_id = sg.группа_id
                 LEFT JOIN проект p ON p.проект_id = g.проект_id
                 WHERE sg.дата_включения <= %(date_to)s::date
                   AND (sg.дата_исключения IS NULL OR sg.дата_исключения >= %(date_from)s::date)
                   AND (%(employee)s::int IS NULL OR s.сотрудник_id = %(employee)s::int)
                   AND (%(category)s::text IS NULL OR {CAT} = %(category)s::text)
                 ORDER BY 1, 4"""),

    dict(id="project_staff", ru="Состав сотрудников, участвующих в проекте",
         en="Staff working on a project", roles=["director"], params=[_req(P_PROJECT)],
         sql=f"""SELECT {FIO} AS "Сотрудник", {CAT} AS "Категория", d.наименование AS "Отдел",
                        sg.дата_включения AS "С", sg.дата_исключения AS "По"
                 FROM сотрудник_группа sg
                 JOIN группа g ON g.группа_id = sg.группа_id
                 JOIN сотрудник s ON s.сотрудник_id = sg.сотрудник_id
                 JOIN отдел d ON d.отдел_id = s.отдел_id
                 WHERE g.проект_id = %(project)s::int ORDER BY 2, 1"""),
]

DOCS_BY_ID = {d["id"]: d for d in DOCS}
