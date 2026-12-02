import oracledb

from ..db import call_procedure, execute, insert_returning_id, paginate, query_all, query_one, transactional
from ..errors import AppError, NotFound
from ..validation import Validator

PRIORITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
CHANNELS = ("PHONE", "EMAIL", "WEB", "WALK_IN")
STATUSES = ("OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED", "CANCELLED")

_PRIORITY_ORDER = "DECODE(sr.priority, 'CRITICAL', 1, 'HIGH', 2, 'MEDIUM', 3, 4)"


def list_requests(status=None, priority=None, q=None, page=1):
    sql = f"""SELECT sr.*, c.customer_name, wo.work_order_id, wo.status AS wo_status
                FROM service_requests sr
                JOIN customers c ON c.customer_id = sr.customer_id
                LEFT JOIN work_orders wo ON wo.request_id = sr.request_id AND wo.status <> 'CANCELLED'
               WHERE 1 = 1"""
    params = {}
    if status == "ACTIVE":
        sql += " AND sr.status IN ('OPEN', 'IN_PROGRESS')"
    elif status in STATUSES:
        sql += " AND sr.status = :status"
        params["status"] = status
    if priority in PRIORITIES:
        sql += " AND sr.priority = :priority"
        params["priority"] = priority
    if q:
        sql += " AND (UPPER(sr.title) LIKE :q OR UPPER(c.customer_name) LIKE :q)"
        params["q"] = f"%{q.strip().upper()}%"
    sql += f" ORDER BY CASE WHEN sr.status IN ('OPEN', 'IN_PROGRESS') THEN 0 ELSE 1 END, {_PRIORITY_ORDER}, sr.created_at DESC"
    return paginate(sql, params, page)


def status_counts() -> dict:
    rows = query_all("SELECT status, COUNT(*) AS cnt FROM service_requests GROUP BY status")
    return {r["status"]: r["cnt"] for r in rows}


def get_request(request_id: int) -> dict:
    row = query_one(
        """SELECT sr.*, c.customer_name, c.phone AS customer_phone, c.contact_name,
                  u.full_name AS created_by_name
             FROM service_requests sr
             JOIN customers c ON c.customer_id = sr.customer_id
             LEFT JOIN users u ON u.user_id = sr.created_by
            WHERE sr.request_id = :id""",
        {"id": request_id},
    )
    if not row:
        raise NotFound("Service request not found.")
    return row


def request_work_orders(request_id: int) -> list[dict]:
    return query_all(
        "SELECT * FROM v_work_order_details WHERE request_id = :id ORDER BY created_at DESC",
        {"id": request_id},
    )


def _validate(form) -> dict:
    v = Validator(form)
    v.number("customer_id", "Customer", required=True, integer=True)
    v.text("title", "Title", required=True, max_len=150, min_len=5)
    v.text("description", "Description", required=True, max_len=2000, min_len=10)
    v.choice("priority", "Priority", PRIORITIES, default="MEDIUM")
    v.choice("channel", "Channel", CHANNELS, default="PHONE")
    return v.raise_if_errors()


@transactional
def create_request(form, user_id: int) -> int:
    data = _validate(form)
    return insert_returning_id(
        """INSERT INTO service_requests (customer_id, title, description, priority, channel, created_by)
           VALUES (:customer_id, :title, :description, :priority, :channel, :created_by)
           RETURNING request_id INTO :new_id""",
        {**data, "created_by": user_id},
    )


@transactional
def update_request(request_id: int, form) -> None:
    current = get_request(request_id)
    if current["status"] not in ("OPEN", "IN_PROGRESS"):
        raise AppError("Only open or in-progress requests can be edited.")
    data = _validate({**form, "customer_id": current["customer_id"]})
    execute(
        """UPDATE service_requests
              SET title = :title, description = :description, priority = :priority, channel = :channel
            WHERE request_id = :id""",
        {k: data[k] for k in ("title", "description", "priority", "channel")} | {"id": request_id},
    )


@transactional
def cancel_request(request_id: int) -> None:
    if execute(
        "UPDATE service_requests SET status = 'CANCELLED' WHERE request_id = :id AND status = 'OPEN'",
        {"id": request_id},
    ) == 0:
        raise AppError("Only OPEN requests without an active work order can be cancelled.")


@transactional
def close_request(request_id: int) -> None:
    if execute(
        "UPDATE service_requests SET status = 'CLOSED' WHERE request_id = :id AND status = 'RESOLVED'",
        {"id": request_id},
    ) == 0:
        raise AppError("Only RESOLVED requests can be closed.")


@transactional
def create_work_order(request_id: int, form, user_id: int) -> int:
    """Convert a request into a work order via the sp_create_work_order procedure."""
    v = Validator(form)
    cost = v.number("estimated_cost", "Estimated cost", required=True, min_value=0, max_value=99999999)
    v.raise_if_errors()
    (work_order_id,) = call_procedure(
        "sp_create_work_order", [request_id, cost, user_id], out_types=(oracledb.NUMBER,)
    )
    return int(work_order_id)
