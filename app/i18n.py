"""Переводы интерфейса (ru / en). Язык берётся из настроек пользователя (g.lang).
Если ключа нет в словаре, показывается сам ключ, так ошибка сразу видна на экране."""
from flask import g

TEXTS = {
    "ru": {
        "app_title": "ИС проектной организации", "login_title": "Вход в систему",
        "login": "Логин", "password": "Пароль", "sign_in": "Войти", "logout": "Выйти",
        "login_empty": "Заполните все поля.", "login_wrong": "Неверный логин или пароль.",
        "login_disabled": "Учётная запись отключена. Обратитесь к администратору.",
        "welcome": "Добро пожаловать", "your_role": "Ваша роль", "open": "Открыть",
        "home_refs": "Нормативно-справочная информация.", "home_data": "Основные таблицы и связи.",
        "home_docs": "Готовые выходные документы и экспорт.", "home": "На главную",
        "menu_refs": "Справочники", "menu_data": "Данные", "menu_docs": "Документы",
        "menu_admin": "Администрирование", "menu_misc": "Разное", "menu_help": "Справка",
        "settings": "Настройка", "change_password": "Сменить пароль",
        "user_guide": "Руководство пользователя", "about": "О программе",
        "users": "Пользователи", "journal": "Журнал действий",
        "search": "Поиск…", "find": "Найти", "add": "Добавить", "edit": "Изменить",
        "delete": "Удалить", "save": "Сохранить", "cancel": "Отмена", "actions": "Действия",
        "no_data": "Данных нет.", "total": "Всего", "total_sum": "Итого",
        "confirm_delete": "Подтверждение удаления", "confirm_delete_text": "Удалить выбранную запись? Это действие нельзя отменить.",
        "run": "Выполнить", "rows_shown": "Показано строк: {n}", "rows_cut": "результат обрезан",
        "sql_console": "Свой SQL-запрос", "sql_hint": "Разрешены только запросы на чтение (SELECT).",
        "sql_empty": "Введите запрос.", "sql_only_select": "Разрешены только запросы на чтение: SELECT, WITH, EXPLAIN.",
        "sql_error": "Ошибка запроса: {msg}",
        "saved": "Настройки сохранены.", "created": "Запись добавлена.", "updated": "Изменения сохранены.", "deleted": "Запись удалена.",
        "err_required": "Обязательное поле.", "err_format": "Неверный формат значения.",
        "err_toolong": "Слишком длинное значение (максимум {n}).", "err_choice": "Недопустимое значение.",
        "db_unique": "Такая запись уже существует.", "db_fk": "Указана несуществующая связанная запись.",
        "db_fk_delete": "Нельзя удалить: запись используется в других таблицах.",
        "db_check": "Значение нарушает ограничение ({name}).", "db_notnull": "Не заполнено обязательное поле {name}.",
        "db_other": "Ошибка базы данных: {msg}", "db_exclusion": "Период пересекается с уже существующим.",
        "db_head_wrong_dept": "Начальник отдела должен быть сотрудником своего отдела.",
        "set_lang": "Язык интерфейса", "set_theme": "Тема", "theme_light": "Светлая", "theme_dark": "Тёмная",
        "set_font": "Размер шрифта", "set_cb": "Режим для дальтоников", "set_cb_hint": "Меняет красно-зелёные цвета на синий и оранжевый.",
        "pw_old": "Старый пароль", "pw_new": "Новый пароль", "pw_repeat": "Повторите новый пароль",
        "pw_old_wrong": "Старый пароль введён неверно.", "pw_mismatch": "Новые пароли не совпадают.",
        "pw_length": "Пароль: от 6 символов, не длиннее 72 байт.", "pw_same": "Новый пароль совпадает со старым.",
        "pw_changed": "Пароль изменён.", "pw_reset": "Сбросить",
        "role": "Роль", "active": "Активен", "enable": "Включить", "disable": "Отключить",
        "user_add": "Новый пользователь", "user_bad_login": "Логин: 3–30 символов, латиница, цифры, _ . -",
        "user_self": "Нельзя отключить самого себя.", "linked_employee": "Связанный сотрудник",
        "linked_employee_hint": "Для начальника отдела нужен: по нему определяется отдел.",
        "only_errors": "Только ошибки", "time": "Время", "action": "Действие", "details": "Подробности",
        "guide_note": "Подробное руководство со скриншотами входит в отчёт.",
        "about_text": "Информационная система проектной организации: сотрудники, договоры, проекты, оборудование.",
        "about_version": "Версия", "about_stack": "Технологии", "about_variant": "Вариант", "about_author": "Автор",
        "error_400": "Некорректный запрос.", "error_403": "Доступ запрещён.", "error_404": "Страница не найдена.",
        "error_500": "Внутренняя ошибка сервера.",
        "p_dept": "Отдел", "p_category": "Категория", "p_age_from": "Возраст от", "p_age_to": "Возраст до",
        "p_from": "С даты", "p_to": "По дату", "p_date": "На дату", "p_contract": "Договор",
        "p_project": "Проект", "p_employee": "Сотрудник",
    },
    "en": {
        "app_title": "Project Organization IS", "login_title": "Sign in",
        "login": "Login", "password": "Password", "sign_in": "Sign in", "logout": "Log out",
        "login_empty": "Please fill in all fields.", "login_wrong": "Wrong login or password.",
        "login_disabled": "This account is disabled. Contact the administrator.",
        "welcome": "Welcome", "your_role": "Your role", "open": "Open",
        "home_refs": "Reference data.", "home_data": "Main tables and links.",
        "home_docs": "Ready-made reports and export.", "home": "Home",
        "menu_refs": "References", "menu_data": "Data", "menu_docs": "Documents",
        "menu_admin": "Administration", "menu_misc": "Misc", "menu_help": "Help",
        "settings": "Settings", "change_password": "Change password",
        "user_guide": "User guide", "about": "About",
        "users": "Users", "journal": "Action log",
        "search": "Search…", "find": "Find", "add": "Add", "edit": "Edit",
        "delete": "Delete", "save": "Save", "cancel": "Cancel", "actions": "Actions",
        "no_data": "No data.", "total": "Total", "total_sum": "Total",
        "confirm_delete": "Confirm deletion", "confirm_delete_text": "Delete the selected record? This cannot be undone.",
        "run": "Run", "rows_shown": "Rows shown: {n}", "rows_cut": "result truncated",
        "sql_console": "Custom SQL query", "sql_hint": "Read-only queries (SELECT) only.",
        "sql_empty": "Enter a query.", "sql_only_select": "Only read queries are allowed: SELECT, WITH, EXPLAIN.",
        "sql_error": "Query error: {msg}",
        "saved": "Settings saved.", "created": "Record added.", "updated": "Changes saved.", "deleted": "Record deleted.",
        "err_required": "Required field.", "err_format": "Invalid value format.",
        "err_toolong": "Value too long (max {n}).", "err_choice": "Invalid value.",
        "db_unique": "Such a record already exists.", "db_fk": "The referenced record does not exist.",
        "db_fk_delete": "Cannot delete: the record is used in other tables.",
        "db_check": "Value violates a constraint ({name}).", "db_notnull": "Required field {name} is empty.",
        "db_other": "Database error: {msg}", "db_exclusion": "The period overlaps an existing one.",
        "db_head_wrong_dept": "The department head must be an employee of their own department.",
        "set_lang": "Interface language", "set_theme": "Theme", "theme_light": "Light", "theme_dark": "Dark",
        "set_font": "Font size", "set_cb": "Color-blind mode", "set_cb_hint": "Replaces red/green with blue and orange.",
        "pw_old": "Old password", "pw_new": "New password", "pw_repeat": "Repeat new password",
        "pw_old_wrong": "The old password is wrong.", "pw_mismatch": "New passwords do not match.",
        "pw_length": "Password: at least 6 characters, at most 72 bytes.", "pw_same": "The new password equals the old one.",
        "pw_changed": "Password changed.", "pw_reset": "Reset",
        "role": "Role", "active": "Active", "enable": "Enable", "disable": "Disable",
        "user_add": "New user", "user_bad_login": "Login: 3-30 characters, Latin letters, digits, _ . -",
        "user_self": "You cannot disable yourself.", "linked_employee": "Linked employee",
        "linked_employee_hint": "Required for a department head: the department is taken from it.",
        "only_errors": "Errors only", "time": "Time", "action": "Action", "details": "Details",
        "guide_note": "The detailed guide with screenshots is part of the report.",
        "about_text": "Information system of a project organization: staff, contracts, projects, equipment.",
        "about_version": "Version", "about_stack": "Stack", "about_variant": "Variant", "about_author": "Author",
        "error_400": "Bad request.", "error_403": "Access denied.", "error_404": "Page not found.",
        "error_500": "Internal server error.",
        "p_dept": "Department", "p_category": "Category", "p_age_from": "Age from", "p_age_to": "Age to",
        "p_from": "From date", "p_to": "To date", "p_date": "On date", "p_contract": "Contract",
        "p_project": "Project", "p_employee": "Employee",
    },
}

TABLES_EN = {
    "город": "Cities", "улица": "Streets", "банк": "Banks", "должность": "Positions",
    "специальность": "Specialties", "квалификация": "Qualifications", "место_работы": "Workplaces",
    "тип_оборудования": "Equipment types", "отдел": "Departments", "сотрудник": "Employees",
    "конструктор": "Designers", "техник": "Technicians", "инженер": "Engineers",
    "организация": "Organizations", "трудовая_книжка": "Employment records", "договор": "Contracts",
    "проект": "Projects", "группа": "Groups", "оборудование": "Equipment",
    "работы": "Works", "сотрудник_группа": "Group members",
    "договор_проект": "Contract-project links", "проект_оборудование": "Project equipment",
    "техник_оборудование": "Technician equipment", "работа_оборудование": "Work equipment",
}

COLUMNS_EN = {
    "название": "Name", "наименование": "Name", "бик": "BIC", "инн": "TIN",
    "номер_корр_счета": "Correspondent account", "наименование_окпдтр": "Position (OKPDTR)",
    "начальник": "Head", "фамилия": "Last name", "имя": "First name", "отчество": "Middle name",
    "пол": "Sex", "дата_рождения": "Birth date", "номер_дома": "House no.", "трудовой_стаж": "Work experience",
    "отдел": "Department", "город": "City", "улица": "Street", "сотрудник": "Employee",
    "число_авторских_свидетельств": "Author certificates", "код_ок_028_2012": "OK 028-2012 code",
    "аббревиатура": "Abbreviation", "номер_расчетного_счета": "Settlement account", "банк": "Bank",
    "организация": "Organization", "запись": "Record", "должность": "Position",
    "специальность": "Specialty", "квалификация": "Qualification", "место_работы": "Workplace",
    "тип_записи": "Record type", "дата_записи": "Record date", "причина_прекращения": "Termination reason",
    "основание_вид_документа": "Basis: document type", "основание_номер": "Basis: number",
    "основание_дата": "Basis: date", "договор": "Contract", "дата_заключения": "Signing date",
    "суммарная_стоимость": "Total cost", "руководитель": "Manager", "проект": "Project",
    "дата_начала": "Start date", "дата_окончания": "End date", "стоимость": "Cost", "группа": "Group",
    "оборудование": "Equipment", "тип_оборудования": "Equipment type", "работа": "Work",
    "объем": "Volume", "дата": "Date", "дата_включения": "Joined", "дата_исключения": "Left",
    "дата_начала_использования": "Usage start", "дата_окончания_использования": "Usage end",
}


def _lang():
    return g.get("lang", "ru")


def t(key, **kw):
    text = TEXTS[_lang()].get(key) or TEXTS["ru"].get(key) or key
    return text.format(**kw) if kw else text


def _pretty(name):
    s = name.replace("_", " ")
    return s[:1].upper() + s[1:]


def table_title(name):
    return TABLES_EN.get(name, _pretty(name)) if _lang() == "en" else _pretty(name)


def column_title(name):
    base = name[:-3] if name.endswith("_id") else name  # город_id -> Город
    if _lang() == "en":
        return COLUMNS_EN.get(base, _pretty(base))
    return _pretty(base)
