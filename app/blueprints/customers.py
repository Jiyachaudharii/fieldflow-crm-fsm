from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import AppError
from ..security import ADMIN, OFFICE_ROLES, current_user, roles_required
from ..services import customers as svc
from ..services import interactions as interaction_svc
from ..services import service_requests as request_svc
from . import handle_form_error, page_arg

bp = Blueprint("customers", __name__, url_prefix="/customers")


@bp.route("/")
@roles_required(*OFFICE_ROLES)
def index():
    q = request.args.get("q", "").strip()
    ctype = request.args.get("type", "")
    return render_template("customers/list.html", page=svc.list_customers(q, ctype, page_arg()),
                           q=q, ctype=ctype, types=svc.CUSTOMER_TYPES)


@bp.route("/new", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def create():
    errors, form = {}, request.form
    if request.method == "POST":
        try:
            customer_id = svc.create_customer(form, current_user()["user_id"])
            flash("Customer created.", "success")
            return redirect(url_for("customers.detail", customer_id=customer_id))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("customers/form.html", form=form, errors=errors, customer=None, types=svc.CUSTOMER_TYPES)


@bp.route("/<int:customer_id>")
@roles_required(*OFFICE_ROLES)
def detail(customer_id):
    return render_template(
        "customers/detail.html",
        customer=svc.get_customer(customer_id),
        requests=svc.customer_requests(customer_id),
        history=svc.customer_history(customer_id),
        interactions=svc.customer_interactions(customer_id),
        interaction_types=interaction_svc.INTERACTION_TYPES,
        priorities=request_svc.PRIORITIES,
        channels=request_svc.CHANNELS,
    )


@bp.route("/<int:customer_id>/edit", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def edit(customer_id):
    customer = svc.get_customer(customer_id)
    errors, form = {}, request.form if request.method == "POST" else customer
    if request.method == "POST":
        try:
            svc.update_customer(customer_id, request.form)
            flash("Customer updated.", "success")
            return redirect(url_for("customers.detail", customer_id=customer_id))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("customers/form.html", form=form, errors=errors, customer=customer, types=svc.CUSTOMER_TYPES)


@bp.route("/<int:customer_id>/delete", methods=["POST"])
@roles_required(ADMIN)
def delete(customer_id):
    try:
        svc.delete_customer(customer_id)
        flash("Customer deleted.", "success")
        return redirect(url_for("customers.index"))
    except AppError as err:
        flash(err.message, "danger")
        return redirect(url_for("customers.detail", customer_id=customer_id))
