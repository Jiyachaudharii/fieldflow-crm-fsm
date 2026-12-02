from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import AppError
from ..security import ADMIN, OFFICE_ROLES, roles_required
from ..services import appointments as appt_svc
from ..services import technicians as svc
from . import handle_form_error

bp = Blueprint("technicians", __name__, url_prefix="/technicians")


@bp.route("/")
@roles_required(*OFFICE_ROLES)
def index():
    return render_template("technicians/list.html", technicians=svc.list_technicians(),
                           availability=svc.AVAILABILITY)


@bp.route("/new", methods=["GET", "POST"])
@roles_required(ADMIN)
def create():
    errors, form = {}, request.form
    if request.method == "POST":
        try:
            tech_id = svc.create_technician(request.form)
            flash("Technician registered. They can now sign in.", "success")
            return redirect(url_for("technicians.detail", technician_id=tech_id))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("technicians/form.html", form=form, errors=errors, tech=None,
                           skill_levels=svc.SKILL_LEVELS, availability=svc.AVAILABILITY)


@bp.route("/<int:technician_id>")
@roles_required(*OFFICE_ROLES)
def detail(technician_id):
    return render_template(
        "technicians/detail.html",
        tech=svc.get_technician(technician_id),
        open_jobs=svc.technician_jobs(technician_id, open_only=True),
        visits=appt_svc.list_appointments("upcoming", technician_id=technician_id, status="SCHEDULED"),
        availability=svc.AVAILABILITY,
    )


@bp.route("/<int:technician_id>/edit", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def edit(technician_id):
    tech = svc.get_technician(technician_id)
    errors, form = {}, request.form if request.method == "POST" else tech
    if request.method == "POST":
        try:
            svc.update_technician(technician_id, request.form)
            flash("Technician updated.", "success")
            return redirect(url_for("technicians.detail", technician_id=technician_id))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("technicians/form.html", form=form, errors=errors, tech=tech,
                           skill_levels=svc.SKILL_LEVELS, availability=svc.AVAILABILITY)


@bp.route("/<int:technician_id>/availability", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def set_availability(technician_id):
    try:
        svc.set_availability(technician_id, request.form.get("availability", ""))
        flash("Availability updated.", "success")
    except AppError as err:
        handle_form_error(err)
    return redirect(request.referrer or url_for("technicians.index"))
