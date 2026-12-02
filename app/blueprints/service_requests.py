from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import AppError
from ..security import OFFICE_ROLES, current_user, roles_required
from ..services import customers as customer_svc
from ..services import service_requests as svc
from . import handle_form_error, page_arg

bp = Blueprint("requests", __name__, url_prefix="/requests")


@bp.route("/")
@roles_required(*OFFICE_ROLES)
def index():
    status = request.args.get("status", "ACTIVE")
    priority = request.args.get("priority", "")
    q = request.args.get("q", "").strip()
    return render_template("requests/list.html", page=svc.list_requests(status, priority, q, page_arg()),
                           counts=svc.status_counts(), status=status, priority=priority, q=q,
                           statuses=svc.STATUSES, priorities=svc.PRIORITIES)


def _form_context(**extra):
    return dict(customers=customer_svc.customer_options(), priorities=svc.PRIORITIES, channels=svc.CHANNELS, **extra)


@bp.route("/new", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def create():
    errors = {}
    form = request.form if request.method == "POST" else {"customer_id": request.args.get("customer_id", "")}
    if request.method == "POST":
        try:
            request_id = svc.create_request(request.form, current_user()["user_id"])
            flash("Service request logged.", "success")
            return redirect(url_for("requests.detail", request_id=request_id))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("requests/form.html", **_form_context(form=form, errors=errors, sr=None))


@bp.route("/<int:request_id>")
@roles_required(*OFFICE_ROLES)
def detail(request_id):
    return render_template("requests/detail.html", sr=svc.get_request(request_id),
                           work_orders=svc.request_work_orders(request_id))


@bp.route("/<int:request_id>/edit", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def edit(request_id):
    sr = svc.get_request(request_id)
    errors, form = {}, request.form if request.method == "POST" else sr
    if request.method == "POST":
        try:
            svc.update_request(request_id, request.form)
            flash("Service request updated.", "success")
            return redirect(url_for("requests.detail", request_id=request_id))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("requests/form.html", **_form_context(form=form, errors=errors, sr=sr))


@bp.route("/<int:request_id>/work-order", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def create_work_order(request_id):
    try:
        wo_id = svc.create_work_order(request_id, request.form, current_user()["user_id"])
        flash("Work order created. Next step: assign a technician.", "success")
        return redirect(url_for("work_orders.detail", work_order_id=wo_id))
    except AppError as err:
        handle_form_error(err)
        return redirect(url_for("requests.detail", request_id=request_id))


@bp.route("/<int:request_id>/cancel", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def cancel(request_id):
    try:
        svc.cancel_request(request_id)
        flash("Service request cancelled.", "success")
    except AppError as err:
        flash(err.message, "danger")
    return redirect(url_for("requests.detail", request_id=request_id))


@bp.route("/<int:request_id>/close", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def close(request_id):
    try:
        svc.close_request(request_id)
        flash("Service request closed.", "success")
    except AppError as err:
        flash(err.message, "danger")
    return redirect(url_for("requests.detail", request_id=request_id))
