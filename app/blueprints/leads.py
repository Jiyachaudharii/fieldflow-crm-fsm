from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import AppError
from ..security import OFFICE_ROLES, current_user, roles_required
from ..services import customers as customer_svc
from ..services import leads as svc
from . import handle_form_error

bp = Blueprint("leads", __name__, url_prefix="/leads")


@bp.route("/")
@roles_required(*OFFICE_ROLES)
def index():
    status = request.args.get("status", "")
    q = request.args.get("q", "").strip()
    return render_template("leads/list.html", leads=svc.list_leads(status, q), pipeline=svc.pipeline_summary(),
                           status=status, q=q, statuses=svc.LEAD_STATUSES)


def _form_context(**extra):
    return dict(sources=svc.LEAD_SOURCES, statuses=svc.EDITABLE_STATUSES, owners=svc.owner_options(), **extra)


@bp.route("/new", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def create():
    errors = {}
    form = request.form if request.method == "POST" else {"owner_user_id": current_user()["user_id"]}
    if request.method == "POST":
        try:
            svc.create_lead(request.form)
            flash("Lead added to the pipeline.", "success")
            return redirect(url_for("leads.index"))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("leads/form.html", **_form_context(form=form, errors=errors, lead=None))


@bp.route("/<int:lead_id>/edit", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def edit(lead_id):
    lead = svc.get_lead(lead_id)
    errors, form = {}, request.form if request.method == "POST" else lead
    if request.method == "POST":
        try:
            svc.update_lead(lead_id, request.form)
            flash("Lead updated.", "success")
            return redirect(url_for("leads.index"))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("leads/form.html", **_form_context(form=form, errors=errors, lead=lead))


@bp.route("/<int:lead_id>/convert", methods=["GET", "POST"])
@roles_required(*OFFICE_ROLES)
def convert(lead_id):
    lead = svc.get_lead(lead_id)
    errors = {}
    form = request.form if request.method == "POST" else {
        "customer_name": lead["company_name"] or lead["contact_name"],
        "customer_type": "BUSINESS" if lead["company_name"] else "RESIDENTIAL",
        "contact_name": lead["contact_name"] if lead["company_name"] else "",
        "email": lead["email"], "phone": lead["phone"], "notes": lead["notes"],
    }
    if request.method == "POST":
        try:
            customer_id = svc.convert_lead(lead_id, request.form, current_user()["user_id"])
            flash(f"{lead['contact_name']} converted into a customer.", "success")
            return redirect(url_for("customers.detail", customer_id=customer_id))
        except AppError as err:
            errors = handle_form_error(err)
    return render_template("leads/convert.html", lead=lead, form=form, errors=errors, types=customer_svc.CUSTOMER_TYPES)
