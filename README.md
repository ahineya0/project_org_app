# ИС проектной организации (вариант 16)

Веб-приложение для курсовой работы. Стек: Python, Flask, PostgreSQL (psycopg), Bootstrap.

## Запуск (Windows, PowerShell)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

В `.env` свои параметры PostgreSQL (имя БД, пользователь, пароль).

```
python run.py
```

## Проверка

`python tests/smoke_test.py` прогоняет сценарии по всем ролям, таблицам и документам.
Тест временно меняет данные и пароль admin (возвращает обратно), запускайте на тестовой БД.
