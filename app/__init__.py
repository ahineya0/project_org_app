"""Фабрика приложения Flask: подключает страницы, проверки перед запросом и контекст шаблонов."""
from flask import Flask, g, session, render_template, request

from . import config
from .db import close_dbs, app_db
from .i18n import t, table_title, column_title
from .permissions import REFERENCE_TABLES
from .schema import list_tables
from .security import load_user, check_csrf, csrf_token, can, is_admin


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = config.SECRET_KEY
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.teardown_appcontext(close_dbs)

    from . import auth, main, tables, documents, admin, analytics;
    for module in (auth, main, tables, documents, admin, analytics):
        app.register_blueprint(module.bp)

    @app.before_request
    def before():
        if request.endpoint == "static":
            return
        load_user()
        g.lang = g.user["язык"] if g.user else session.get("lang", "ru")
        check_csrf()

    @app.context_processor
    def inject():
        ctx = dict(t=t, tt=table_title, tc=column_title, can=can, csrf_token=csrf_token,
                   lang=g.get("lang", "ru"), user=g.get("user"), is_admin=is_admin(),
                   theme="light", font_size=16, colorblind=False,
                   ref_tables=[], data_tables=[], docs=[], can_sql=False, analytics_tabs=[])
        u = g.get("user")
        if u:
            from .analytics import available_tabs
            from .documents import available_docs, SQL_ROLES
            names = list_tables(app_db())
            readable = [n for n in names if can(n, "r")]
            ctx.update(theme=u["тема"], font_size=u["размер_шрифта"], colorblind=u["режим_дальтоников"],
                       ref_tables=[n for n in readable if n in REFERENCE_TABLES],
                       data_tables=[n for n in readable if n not in REFERENCE_TABLES],
                       docs=available_docs(),
                       can_sql=u["роль_код"] == "admin" or u["роль_код"] in SQL_ROLES,
                       analytics_tabs=available_tabs())
        return ctx

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def http_error(e):
        return render_template("error.html", code=e.code), e.code

    @app.errorhandler(500)
    def server_error(e):
        return render_template("error.html", code=500), 500

    return app
