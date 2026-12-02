"""Authentication helpers, role-based access control and CSRF protection."""
import hmac
import secrets
from functools import wraps

from flask import abort, current_app, flash, redirect, request, session, url_for

ADMIN, DISPATCHER, TECHNICIAN = "ADMIN", "DISPATCHER", "TECHNICIAN"
OFFICE_ROLES = (ADMIN, DISPATCHER)


def current_user() -> dict | None:
    if "user_id" not in session:
        return None
    return {
        "user_id": session["user_id"],
        "name": session["name"],
        "email": session["email"],
        "role": session["role"],
        "technician_id": session.get("technician_id"),
    }


def is_office() -> bool:
    return session.get("role") in OFFICE_ROLES


def login_user(user: dict) -> None:
    session.clear()  # prevent session fixation
    session.permanent = True
    session["user_id"] = int(user["user_id"])
    session["name"] = user["full_name"]
    session["email"] = user["email"]
    session["role"] = user["user_role"]
    session["technician_id"] = int(user["technician_id"]) if user.get("technician_id") else None
    session["csrf_token"] = secrets.token_urlsafe(32)


def logout_user() -> None:
    session.clear()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if session.get("role") not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


# ------------------------------------------------------------------ CSRF
def csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def verify_csrf() -> None:
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRFToken", "")
        expected = session.get("csrf_token", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, description="Your form expired. Please go back, refresh the page and try again.")


def safe_next_url(target: str | None) -> str | None:
    """Only allow redirects to local paths (prevents open redirects)."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None
