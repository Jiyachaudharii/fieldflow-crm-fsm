import oracledb

from ..db import call_procedure, execute, paginate, query_all, query_one, transactional
from ..errors import AppError, Forbidden, NotFound
from ..security import OFFICE_ROLES, TECHNICIAN
from ..validation import Validator

STATUSES = ("NEW", "ASSIGNED", "SCHEDULED", "IN_PROGRESS", "ON_HOLD", "COMPLETED", "CANCELLED")
OPEN_STATUSES = ("NEW", "ASSIGNED", "SCHEDULED", "IN_PROGRESS", "ON_HOLD")
# Statuses a user may set directly. ASSIGNED/SCHEDULED/COMPLETED are only
# reached through their stored procedures (assign / schedule / complete).
MANUAL_STATUSES = {
    TECHNICIAN: ("IN_PROGRESS", "ON_HOLD"),
    "DISPATCHER": ("IN_PROGRESS", "ON_HOLD", "CANCELLED"),
    "ADMIN": ("IN_PROGRESS", "ON_HOLD", "CANCELLED"),
}


def list_work_orders(status=None, technician_id=None, priority=None, q=None, page=1):
    sql = "SELECT * FROM v_work_order_details WHERE 1 = 1"
    params = {}
    if status == "OPEN":
        sql += " AND status IN ('NEW', 'ASSIGNED', 'SCHEDULED', 'IN_PROGRESS', 'ON_HOLD')"
    elif status in STATUSES:
        sql += " AND status = :status"
        params["status"] = status
    if technician_id:
        sql += " AND technician_id = :tech"
        params["tech"] = technician_id
    if priority:
        sql += " AND priority = :priority"
        params["priority"] = priority
    if q:
        sql += " AND (UPPER(title) LIKE :q OR UPPER(customer_name) LIKE :q OR wo_number LIKE :q)"
        params["q"] = f"%{q.strip().upper()}%"
    sql += """ ORDER BY CASE WHEN status IN ('COMPLETED', 'CANCELLED') THEN 1 ELSE 0 END,
                        DECODE(priority, 'CRITICAL', 1, 'HIGH', 2, 'MEDIUM', 3, 4),
                        created_at DESC"""
    return paginate(sql, params, page)


def status_counts(technician_id=None) -> dict:
    sql = "SELECT status, COUNT(*) AS cnt FROM work_orders"
    params = {}
    if technician_id:
        sql += " WHERE technician_id = :tech"
        params["tech"] = technician_id
    rows = query_all(sql + " GROUP BY status", params)
    return {r["status"]: r["cnt"] for r in rows}


def get_work_order(work_order_id: int, user: dict | None = None) -> dict:
    row = query_one("SELECT * FROM v_work_order_details WHERE work_order_id = :id", {"id": work_order_id})
    if not row:
        raise NotFound("Work order not found.")
    if user and user["role"] == TECHNICIAN and row["technician_id"] != user["technician_id"]:
        raise Forbidden("This work order is assigned to another technician.")
    return row


def allowed_next_statuses(current_status: str) -> list[str]:
    """Ask the database's state machine (fn_wo_transition_allowed) which moves are legal."""
    rows = query_all(
        """SELECT column_value AS status
             FROM TABLE(sys.odcivarchar2list('NEW', 'ASSIGNED', 'SCHEDULED', 'IN_PROGRESS',
                                             'ON_HOLD', 'COMPLETED', 'CANCELLED'))
            WHERE fn_wo_transition_allowed(:cur, column_value) = 'Y'""",
        {"cur": current_status},
    )
    return [r["status"] for r in rows]


def available_actions(wo: dict, user: dict) -> dict:
    allowed = allowed_next_statuses(wo["status"])
    manual = [s for s in MANUAL_STATUSES.get(user["role"], ()) if s in allowed]
    office = user["role"] in OFFICE_ROLES
    return {
        "status_buttons": manual,
        "can_complete": "COMPLETED" in allowed,
        "can_assign": office and wo["status"] in ("NEW", "ASSIGNED", "SCHEDULED", "ON_HOLD"),
        "can_schedule": office and wo["status"] in ("ASSIGNED", "SCHEDULED"),
        "can_edit_estimate": office and wo["status"] in OPEN_STATUSES,
    }


def audit_trail(work_order_id: int) -> list[dict]:
    return query_all(
        "SELECT * FROM status_audit WHERE work_order_id = :id ORDER BY changed_at, audit_id",
        {"id": work_order_id},
    )


def work_order_appointments(work_order_id: int) -> list[dict]:
    return query_all(
        """SELECT a.*, u.full_name AS technician_name
             FROM appointments a
             JOIN technicians t ON t.technician_id = a.technician_id
             JOIN users u ON u.user_id = t.user_id
            WHERE a.work_order_id = :id
            ORDER BY a.scheduled_start""",
        {"id": work_order_id},
    )


def service_record(work_order_id: int) -> dict | None:
    return query_one("SELECT * FROM service_history WHERE work_order_id = :id", {"id": work_order_id})


@transactional
def assign_technician(work_order_id: int, form) -> None:
    v = Validator(form)
    tech_id = v.number("technician_id", "Technician", required=True, integer=True)
    v.raise_if_errors()
    call_procedure("sp_assign_technician", [work_order_id, tech_id])


@transactional
def change_status(work_order_id: int, new_status: str, user: dict) -> None:
    wo = get_work_order(work_order_id, user)
    if new_status not in MANUAL_STATUSES.get(user["role"], ()):
        raise Forbidden("You are not allowed to set that status.")
    if new_status == "CANCELLED":
        execute(
            "UPDATE appointments SET status = 'CANCELLED' WHERE work_order_id = :id AND status = 'SCHEDULED'",
            {"id": work_order_id},
        )
    # The trigger trg_wo_validate rejects illegal transitions with ORA-20004,
    # and trg_wo_status_audit records the change.
    execute(
        "UPDATE work_orders SET status = :status WHERE work_order_id = :id",
        {"status": new_status, "id": wo["work_order_id"]},
    )


@transactional
def complete(work_order_id: int, form, user: dict) -> int:
    get_work_order(work_order_id, user)  # access check
    v = Validator(form)
    summary = v.text("work_summary", "Work summary", required=True, min_len=10, max_len=2000)
    cost = v.number("actual_cost", "Final cost", required=True, min_value=0, max_value=99999999)
    hours = v.number("labor_hours", "Labor hours", min_value=0.25, max_value=100)
    rating = v.number("customer_rating", "Customer rating", integer=True, min_value=1, max_value=5)
    v.raise_if_errors()
    (history_id,) = call_procedure(
        "sp_complete_work_order",
        [work_order_id, summary, cost, hours, rating],
        out_types=(oracledb.NUMBER,),
    )
    return int(history_id)


@transactional
def update_estimate(work_order_id: int, form) -> None:
    v = Validator(form)
    cost = v.number("estimated_cost", "Estimated cost", required=True, min_value=0, max_value=99999999)
    v.raise_if_errors()
    if execute(
        """UPDATE work_orders SET estimated_cost = :cost
            WHERE work_order_id = :id AND status NOT IN ('COMPLETED', 'CANCELLED')""",
        {"cost": cost, "id": work_order_id},
    ) == 0:
        raise AppError("The estimate can only be changed on open work orders.")
