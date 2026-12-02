from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from ..errors import AppError
from ..security import login_required, login_user, logout_user, safe_next_url
from ..services import auth as auth_service
from . import handle_form_error

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard.index"))
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        try:
            user = auth_service.authenticate(email, request.form.get("password", ""))
        except AppError as err:
            flash(err.message, "danger")
            return render_template("auth/login.html", email=email), 403
        if user is None:
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=email), 401
        login_user(user)
        flash(f"Welcome back, {user['full_name'].split()[0]}.", "success")
        return redirect(safe_next_url(request.args.get("next")) or url_for("dashboard.index"))
    return render_template("auth/login.html", email=email)


@bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/account/password", methods=["GET", "POST"])
@login_required
def change_password():
    errors = {}
    if request.method == "POST":
        try:
            auth_service.change_password(session["user_id"], request.form)
            flash("Your password has been updated.", "success")
            return redirect(url_for("dashboard.index"))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("auth/change_password.html", errors=errors)
