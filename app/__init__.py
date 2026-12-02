"""FieldFlow - CRM and Field Service Management platform (Flask + Oracle)."""
from datetime import date, datetime

import oracledb
from flask import Flask, flash, redirect, render_template, request, url_for

from . import db
from .config import Config
from .errors import AppError, Forbidden, NotFound, is_connection_error
from .security import csrf_token, current_user, verify_csrf


def create_app(config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("FLASK_SECRET_KEY is not set. Copy .env.example to .env and fill it in.")

    db.init_app(app)
    _register_blueprints(app)
    _register_template_helpers(app)
    _register_error_handlers(app)

    app.before_request(verify_csrf)

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; font-src 'self'; frame-ancestors 'none'",
        )
        return response

    return app


def _register_blueprints(app: Flask) -> None:
    from .blueprints import (appointments, auth, customers, dashboard, history, interactions, leads,
                             reports, service_requests, technicians, users, work_orders)

    for module in (auth, dashboard, customers, leads, interactions, service_requests, work_orders,
                   technicians, appointments, history, reports, users):
        app.register_blueprint(module.bp)


# ----------------------------------------------------------- template helpers
STATUS_LABELS = {"IN_PROGRESS": "In progress", "ON_HOLD": "On hold", "OFF_DUTY": "Off duty",
                 "ON_LEAVE": "On leave", "NO_SHOW": "No-show", "WALK_IN": "Walk-in", "SITE_VISIT": "Site visit"}


def label(value) -> str:
    if value is None:
        return ""
    value = str(value)
    return STATUS_LABELS.get(value, value.replace("_", " ").capitalize())


def money(value, cents: bool = False) -> str:
    if value is None:
        return "-"
    return f"${value:,.2f}" if cents else f"${value:,.0f}"


def dt(value, fmt: str = "%b %d, %Y %I:%M %p") -> str:
    if not value:
        return "-"
    return value.strftime(fmt).replace(" 0", " ")


def d(value) -> str:
    if not value:
        return "-"
    return value.strftime("%b %d, %Y").replace(" 0", " ")


def time_only(value) -> str:
    return value.strftime("%I:%M %p").lstrip("0") if value else "-"


def ago(value) -> str:
    if not value:
        return "-"
    if isinstance(value, date) and not isinstance(value, datetime):
        value = datetime.combine(value, datetime.min.time())
    seconds = (datetime.now() - value).total_seconds()
    future = seconds < 0
    seconds = abs(seconds)
    for unit, size in (("day", 86400), ("hour", 3600), ("minute", 60)):
        if seconds >= size:
            n = int(seconds // size)
            text = f"{n} {unit}{'s' if n != 1 else ''}"
            return f"in {text}" if future else f"{text} ago"
    return "just now"


def datetime_local(value) -> str:
    return value.strftime("%Y-%m-%dT%H:%M") if value else ""


def initials(name: str) -> str:
    parts = [p for p in (name or "").replace(".", "").split() if p]
    return "".join(p[0] for p in parts[:2]).upper() or "?"


def _register_template_helpers(app: Flask) -> None:
    app.jinja_env.filters.update(label=label, money=money, dt=dt, d=d, time_only=time_only,
                                 ago=ago, datetime_local=datetime_local, initials=initials)
    # opts(('A_B', ...)) -> [('A_B', 'A b'), ...] for <select> options
    # Globals (unlike context processors) are also visible inside imported macros
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["opts"] = lambda values: [(v, label(v)) for v in values]
    # row_opts(rows, 'user_id', 'full_name') -> [(1, 'Alex Morgan'), ...]
    app.jinja_env.globals["row_opts"] = lambda rows, key, text: [(r[key], r[text]) for r in rows]

    @app.context_processor
    def inject_globals():
        return {"current_user": current_user(), "now": datetime.now()}


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        # Unhandled AppErrors (e.g. NotFound/Forbidden raised by a service)
        if isinstance(err, (NotFound, Forbidden)):
            return render_template("errors/error.html", code=err.status_code, message=err.message), err.status_code
        flash(err.message, "danger")
        return redirect(request.referrer or url_for("dashboard.index"))

    @app.errorhandler(oracledb.DatabaseError)
    def handle_db_error(err):
        app.logger.exception("Unhandled database error")
        if is_connection_error(err):
            msg = "FieldFlow cannot reach the Oracle database right now. Check that the database is running."
            return render_template("errors/error.html", code=503, message=msg), 503
        return render_template("errors/error.html", code=500,
                               message="An unexpected database error occurred."), 500

    for code, msg in ((400, "The request could not be processed."),
                      (403, "You do not have permission to view this page."),
                      (404, "We could not find that page."),
                      (500, "Something went wrong on our side.")):
        def handler(err, code=code, msg=msg):
            description = getattr(err, "description", None)
            message = description if code == 400 and description else msg
            return render_template("errors/error.html", code=code, message=message), code
        app.register_error_handler(code, handler)
