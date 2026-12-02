from datetime import date, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import AppError, Forbidden
from ..security import OFFICE_ROLES, TECHNICIAN, current_user, login_required, roles_required
from ..services import appointments as svc
from ..services import technicians as tech_svc
from . import handle_form_error

bp = Blueprint("appointments", __name__, url_prefix="/appointments")


@bp.route("/")
@login_required
def index():
    user = current_user()
    scope = request.args.get("scope", "upcoming")
    view = request.args.get("view", "board" if user["role"] != TECHNICIAN else "list")
    if user["role"] == TECHNICIAN:
        tech_filter, view = user["technician_id"], "list"
    else:
        tech_filter = request.args.get("technician_id", type=int)

    board = None
    week_start = None
    if view == "board":
        try:
            week_start = date.fromisoformat(request.args.get("start", ""))
        except ValueError:
            week_start = date.today()
        board = svc.schedule_board(week_start, days=7)
    return render_template(
        "appointments/list.html",
        view=view, scope=scope, board=board, week_start=week_start, timedelta=timedelta,
        appointments=svc.list_appointments(scope, tech_filter) if view == "list" else [],
        technician_id=tech_filter,
        technicians=tech_svc.all_options() if user["role"] != TECHNICIAN else [],
    )


@bp.route("/schedule/<int:work_order_id>", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def schedule(work_order_id):
    try:
        svc.schedule(work_order_id, request.form, current_user()["user_id"])
        flash("Visit scheduled.", "success")
    except AppError as err:
        msgs = getattr(err, "errors", None)
        flash(" ".join(msgs.values()) if msgs else err.message, "danger")
    return redirect(url_for("work_orders.detail", work_order_id=work_order_id) + "#schedule")


@bp.route("/<int:appointment_id>/edit", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def edit(appointment_id):
    appt = svc.get_appointment(appointment_id)
    if appt["status"] != "SCHEDULED":
        raise Forbidden("Only scheduled appointments can be changed.")
    errors = {}
    form = request.form if request.method == "POST" else {
        "scheduled_start": appt["scheduled_start"].strftime("%Y-%m-%dT%H:%M"),
        "scheduled_end": appt["scheduled_end"].strftime("%Y-%m-%dT%H:%M"),
        "notes": appt["notes"] or "",
    }
    if request.method == "POST":
        try:
            svc.reschedule(appointment_id, request.form)
            flash("Appointment rescheduled.", "success")
            return redirect(url_for("appointments.index", view="list"))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("appointments/edit.html", appt=appt, form=form, errors=errors)


@bp.route("/<int:appointment_id>/cancel", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def cancel(appointment_id):
    try:
        svc.cancel(appointment_id)
        flash("Appointment cancelled.", "success")
    except AppError as err:
        flash(err.message, "danger")
    return redirect(request.referrer or url_for("appointments.index"))
