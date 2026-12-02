from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..errors import AppError
from ..security import OFFICE_ROLES, current_user, roles_required
from ..services import customers as customer_svc
from ..services import interactions as svc
from . import page_arg

bp = Blueprint("interactions", __name__, url_prefix="/interactions")


@bp.route("/")
@roles_required(*OFFICE_ROLES)
def index():
    itype = request.args.get("type", "")
    q = request.args.get("q", "").strip()
    return render_template("interactions/list.html", page=svc.list_interactions(itype, q, page_arg()),
                           itype=itype, q=q, types=svc.INTERACTION_TYPES, customers=customer_svc.customer_options())


@bp.route("/new", methods=["POST"])
@roles_required(*OFFICE_ROLES)
def create():
    try:
        svc.create_interaction(request.form, current_user()["user_id"])
        flash("Interaction logged.", "success")
    except AppError as err:
        flash(" ".join(err.errors.values()) if getattr(err, "errors", None) else err.message, "danger")
    if request.form.get("return_to") == "customer" and request.form.get("customer_id", "").isdigit():
        return redirect(url_for("customers.detail", customer_id=int(request.form["customer_id"])) + "#interactions")
    return redirect(url_for("interactions.index"))
