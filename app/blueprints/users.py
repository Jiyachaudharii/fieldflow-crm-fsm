from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import AppError
from ..security import ADMIN, current_user, roles_required
from ..services import users as svc
from . import handle_form_error

bp = Blueprint("users", __name__, url_prefix="/users")


@bp.route("/")
@roles_required(ADMIN)
def index():
    return render_template("users/list.html", users=svc.list_users())


@bp.route("/new", methods=["GET", "POST"])
@roles_required(ADMIN)
def create():
    errors, form = {}, request.form
    if request.method == "POST":
        try:
            svc.create_user(request.form)
            flash("User created.", "success")
            return redirect(url_for("users.index"))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("users/form.html", form=form, errors=errors, user=None, roles=svc.OFFICE_ROLES)


@bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
@roles_required(ADMIN)
def edit(user_id):
    user = svc.get_user(user_id)
    errors, form = {}, request.form if request.method == "POST" else user
    if request.method == "POST":
        try:
            svc.update_user(user_id, request.form, current_user()["user_id"])
            flash("User updated.", "success")
            return redirect(url_for("users.index"))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("users/form.html", form=form, errors=errors, user=user, roles=svc.OFFICE_ROLES)
