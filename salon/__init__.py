import logging
import os
from pathlib import Path

from flask import Flask, render_template
from psycopg2 import IntegrityError
from werkzeug.exceptions import HTTPException

from . import auth, db, dottie_journal, dottie_radio, manage, public, visits
from .forms import now
from .seed import seed


def create_app():
    app = Flask(__name__)
    app.logger.setLevel(logging.INFO)
    app.secret_key = os.environ["SECRET_KEY"]

    if len(app.secret_key) < 32:
        raise RuntimeError("Установите SECRET_KEY длиной не менее 32 символов.")

    instance = Path(app.instance_path)
    app.config.update(
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=os.getenv("HTTPS_COOKIES") == "1",
        MAX_CONTENT_LENGTH=128 * 1024,
        DOTTIE_JOURNAL_DIRECTORY=instance / "journal-issues",
        DOTTIE_JOURNAL_CACHE=instance / "journal-cache",
        DOTTIE_RADIO_DIRECTORY=instance / "radio",
    )

    app.cli.add_command(seed)
    app.register_blueprint(auth.bp)
    app.register_blueprint(public.bp)
    app.register_blueprint(visits.bp)
    app.register_blueprint(manage.bp)
    app.register_blueprint(dottie_journal.bp)
    app.register_blueprint(dottie_radio.bp)
    app.before_request(auth.load_identity)
    app.jinja_env.globals.update(
        csrf=auth.csrf, today=lambda: now().date(),
        first_visit_discount=visits.FIRST_VISIT_DISCOUNT,
    )
    app.jinja_env.filters["rub"] = (
        lambda n: f"{n:,.2f}".replace(",", " ")
        .rstrip("0")
        .rstrip(".")
        .replace(".", ",")
    )

    @app.errorhandler(HTTPException)
    def http_error(error):
        return (
            render_template("error.html", code=error.code, message=error.description),
            error.code,
        )

    @app.errorhandler(IntegrityError)
    def conflict(error):
        constraint = error.diag.constraint_name
        app.logger.info("Отказ БД: %s", constraint)
        messages = {
            "no_overlap": "Это время уже занято. Выберите другой слот.",
            "no_client_overlap": visits.CLIENT_OVERLAP_MESSAGE,
        }
        message = messages.get(
            constraint, "Проверьте значения: запись уже существует или нарушена связь данных."
        )
        return render_template("error.html", code=409, message=message), 409

    @app.get("/health")
    def health():
        db.fetch_one("SELECT 1")
        return {"status": "ok"}

    @app.get("/docs")
    def route_reference():
        routes = sorted(
            (rule.rule, ", ".join(sorted(rule.methods - {"HEAD", "OPTIONS"})))
            for rule in app.url_map.iter_rules()
            if rule.endpoint != "static"
        )
        return render_template("routes.html", routes=routes)

    return app
