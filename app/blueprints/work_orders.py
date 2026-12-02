from datetime import datetime, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import AppError
from ..security import OFFICE_ROLES, TECHNICIAN, current_user, login_required, roles_required
from ..services import technicians as tech_svc
from ..services import work_orders as svc
from . import handle_form_error, page_arg

bp = Blueprint("work_orders", __name__, url_prefix="/work-orders")


@bp.route("/")
@login_required
def index():
    user = current_user()
    status = request.args.get("status", "OPEN")
    q = request.args.get("q", "").strip()
    priority = request.args.get("priority", "")
    if user["role"] == TECHNICIAN:
        tech_filter = user["technician_id"]
    else:
        tech_filter = request.args.get("technician_id", type=int)
    return render_template(
        "work_orders/list.html",
        page=svc.list_work_orders(status, tech_filter, priority, q, page_arg()),
        counts=svc.status_counts(tech_filter if user["role"] == TECHNICIAN else None),
        status=status, q=q, priority=priority, technician_id=tech_filter,
        statuses=svc.STATUSES, technicians=tech_svc.all_options() if user["role"] != TECHNICIAN else [],
    )


@bp.route("/<int:work_order_id>")
@login_required
def detail(work_order_id):
    user = current_user()
    wo = svc.get_work_order(work_order_id, user)
    next_hour = (datetime.now() + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    return render_template(
        "work_orders/detail.html",
        wo=wo,
        actions=svc.available_actions(wo, user),
        audit=svc.audit_trail(work_order_id),
        appointments=svc.work_order_appointments(work_order_id),
        record=svc.service_record(work_order_id),
        technicians=tech_svc.assignable_options() if user["role"] in OFFICE_ROLES else [],
        default_start=next_hour, default_end=next_hour + timedelta(hours=2),
        errors={},
    )


def _back(work_order_id):
    return redirect(url_for("work_orders.detail", work_order_id=work_order_id))


@bp.route("/<int:work_order_id>/assign", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def assign(work_order_id):
    try:
        svc.assign_technician(work_order_id, request.form)
        flash("Technician assigned. You can now schedule a visit.", "success")
    except AppError as err:
        handle_form_error(err)
    return _back(work_order_id)


@bp.route("/<int:work_order_id>/status", methods=["POST"])
@login_required
def change_status(work_order_id):
    new_status = request.form.get("status", "")
    try:
        svc.change_status(work_order_id, new_status, current_user())
        flash(f"Status changed to {new_status.replace('_', ' ').lower()}.", "success")
    except AppError as err:
        flash(err.message, "danger")
    return _back(work_order_id)


@bp.route("/<int:work_order_id>/complete", methods=["POST"])
@login_required
def complete(work_order_id):
    try:
        svc.complete(work_order_id, request.form, current_user())
        flash("Job completed and saved to service history.", "success")
    except AppError as err:
        msgs = getattr(err, "errors", None)
        flash(" ".join(msgs.values()) if msgs else err.message, "danger")
    return _back(work_order_id)


@bp.route("/<int:work_order_id>/estimate", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def update_estimate(work_order_id):
    try:
        svc.update_estimate(work_order_id, request.form)
        flash("Estimate updated.", "success")
    except AppError as err:
        msgs = getattr(err, "errors", None)
        flash(" ".join(msgs.values()) if msgs else err.message, "danger")
    return _back(work_order_id)
