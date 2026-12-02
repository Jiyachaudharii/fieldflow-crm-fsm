from datetime import date

from flask import Blueprint, render_template, request

from ..security import OFFICE_ROLES, roles_required
from ..services import reports as svc

bp = Blueprint("reports", __name__, url_prefix="/reports")


def _date_arg(name):
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except ValueError:
        return None


@bp.route("/")
@roles_required(*OFFICE_ROLES)
def index():
    date_from, date_to = _date_arg("from"), _date_arg("to")
    revenue = svc.monthly_revenue(12)
    return render_template(
        "reports/index.html",
        cursor_lines=svc.technician_cursor_report(date_from, date_to),
        date_from=date_from, date_to=date_to,
        workload=svc.technician_workload(),
        top_customers=svc.top_customers(),
        priority_stats=svc.priority_stats(),
        lead_funnel=svc.lead_funnel(),
        revenue=revenue,
        chart_data={"revenue": {"labels": [r["label"] for r in revenue],
                                "values": [float(r["revenue"]) for r in revenue],
                                "jobs": [int(r["jobs"]) for r in revenue]}},
    )
