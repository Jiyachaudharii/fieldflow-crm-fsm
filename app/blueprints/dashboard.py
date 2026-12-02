from flask import Blueprint, redirect, render_template, url_for

from ..security import TECHNICIAN, current_user, login_required
from ..services import reports, technicians, work_orders

bp = Blueprint("dashboard", __name__)


@bp.route("/")
def home():
    return redirect(url_for("dashboard.index"))


@bp.route("/dashboard")
@login_required
def index():
    user = current_user()
    if user["role"] == TECHNICIAN:
        tech_id = user["technician_id"]
        return render_template(
            "dashboard/technician.html",
            summary=reports.technician_summary(tech_id),
            jobs=technicians.technician_jobs(tech_id),
            visits=reports.upcoming_appointments(limit=5, technician_id=tech_id),
            activity=reports.recent_activity(limit=6, technician_id=tech_id),
        )

    revenue = reports.monthly_revenue(6)
    status_rows = reports.work_order_status_breakdown()
    workload = reports.technician_workload()
    chart_data = {
        "revenue": {"labels": [r["label"] for r in revenue], "values": [float(r["revenue"]) for r in revenue],
                    "jobs": [int(r["jobs"]) for r in revenue]},
        "status": {"labels": [r["status"] for r in status_rows], "values": [int(r["cnt"]) for r in status_rows]},
        "workload": {"labels": [w["full_name"] for w in workload],
                     "open": [int(w["open_jobs"]) for w in workload],
                     "completed": [int(w["completed_jobs"]) for w in workload]},
    }
    return render_template(
        "dashboard/index.html",
        stats=reports.kpis(),
        chart_data=chart_data,
        activity=reports.recent_activity(limit=8),
        visits=reports.upcoming_appointments(limit=6),
        attention=reports.needs_attention(limit=6),
        wo_counts=work_orders.status_counts(),
    )
