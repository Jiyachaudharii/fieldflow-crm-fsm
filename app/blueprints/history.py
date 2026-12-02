from datetime import date

from flask import Blueprint, render_template, request

from ..security import TECHNICIAN, current_user, login_required
from ..services import history as svc
from ..services import technicians as tech_svc
from . import page_arg

bp = Blueprint("history", __name__, url_prefix="/history")


def _date_arg(name):
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except ValueError:
        return None


@bp.route("/")
@login_required
def index():
    user = current_user()
    q = request.args.get("q", "").strip()
    if user["role"] == TECHNICIAN:
        tech_filter = user["technician_id"]
    else:
        tech_filter = request.args.get("technician_id", type=int)
    date_from, date_to = _date_arg("from"), _date_arg("to")
    page, totals = svc.list_history(tech_filter, q, date_from, date_to, page_arg())
    return render_template("history/list.html", page=page, totals=totals, q=q, technician_id=tech_filter,
                           date_from=date_from, date_to=date_to,
                           technicians=tech_svc.all_options() if user["role"] != TECHNICIAN else [])
