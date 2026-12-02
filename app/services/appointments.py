from datetime import date, datetime, timedelta

import oracledb

from ..db import call_procedure, execute, query_all, query_one, transactional
from ..errors import AppError, NotFound
from ..validation import Validator

_BASE = """SELECT a.*, d.wo_number, d.title, d.priority, d.status AS wo_status, d.customer_name,
                  d.service_address, d.customer_phone, u.full_name AS technician_name
             FROM appointments a
             JOIN v_work_order_details d ON d.work_order_id = a.work_order_id
             JOIN technicians t ON t.technician_id = a.technician_id
             JOIN users u ON u.user_id = t.user_id"""


def list_appointments(scope="upcoming", technician_id=None, status=None) -> list[dict]:
    sql = _BASE + " WHERE 1 = 1"
    params = {}
    if scope == "upcoming":
        sql += " AND a.scheduled_end >= SYSTIMESTAMP"
    elif scope == "past":
        sql += " AND a.scheduled_end < SYSTIMESTAMP"
    if technician_id:
        sql += " AND a.technician_id = :tech"
        params["tech"] = technician_id
    if status in ("SCHEDULED", "COMPLETED", "CANCELLED", "NO_SHOW"):
        sql += " AND a.status = :status"
        params["status"] = status
    order = "DESC" if scope == "past" else "ASC"
    sql += f" ORDER BY a.scheduled_start {order} FETCH FIRST 200 ROWS ONLY"
    return query_all(sql, params)


def get_appointment(appointment_id: int) -> dict:
    row = query_one(_BASE + " WHERE a.appointment_id = :id", {"id": appointment_id})
    if not row:
        raise NotFound("Appointment not found.")
    return row


def schedule_board(start: date, days: int = 7) -> dict:
    """Technicians x days grid of scheduled visits for the dispatch board."""
    end = start + timedelta(days=days)
    techs = query_all(
        """SELECT technician_id, full_name, specialization, availability
             FROM v_technician_workload WHERE is_active = 'Y' ORDER BY full_name"""
    )
    visits = query_all(
        _BASE + """ WHERE a.status IN ('SCHEDULED', 'COMPLETED')
                      AND a.scheduled_start >= :start_d AND a.scheduled_start < :end_d
                    ORDER BY a.scheduled_start""",
        {"start_d": datetime.combine(start, datetime.min.time()),
         "end_d": datetime.combine(end, datetime.min.time())},
    )
    grid = {t["technician_id"]: {start + timedelta(days=i): [] for i in range(days)} for t in techs}
    for v in visits:
        day = v["scheduled_start"].date()
        if v["technician_id"] in grid and day in grid[v["technician_id"]]:
            grid[v["technician_id"]][day].append(v)
    return {"days": [start + timedelta(days=i) for i in range(days)], "technicians": techs, "grid": grid}


def _validate_window(form) -> dict:
    v = Validator(form)
    start = v.datetime_local("scheduled_start", "Start")
    end = v.datetime_local("scheduled_end", "End")
    v.text("notes", "Notes", max_len=500)
    if start and end:
        if end <= start:
            v.add_error("scheduled_end", "End time must be after the start time.")
        elif end - start > timedelta(hours=12):
            v.add_error("scheduled_end", "A single visit cannot be longer than 12 hours.")
        if start < datetime.now() - timedelta(minutes=5):
            v.add_error("scheduled_start", "Visits cannot be scheduled in the past.")
    return v.raise_if_errors()


@transactional
def schedule(work_order_id: int, form, user_id: int) -> int:
    data = _validate_window(form)
    # Overlap is enforced by trigger trg_appointments_no_overlap (ORA-20005)
    (appointment_id,) = call_procedure(
        "sp_schedule_appointment",
        [work_order_id, data["scheduled_start"], data["scheduled_end"], data["notes"], user_id],
        out_types=(oracledb.NUMBER,),
    )
    return int(appointment_id)


@transactional
def reschedule(appointment_id: int, form) -> None:
    data = _validate_window(form)
    if execute(
        """UPDATE appointments
              SET scheduled_start = :s, scheduled_end = :e, notes = :n
            WHERE appointment_id = :id AND status = 'SCHEDULED'""",
        {"s": data["scheduled_start"], "e": data["scheduled_end"], "n": data["notes"], "id": appointment_id},
    ) == 0:
        raise AppError("Only scheduled appointments can be changed.")


@transactional
def cancel(appointment_id: int) -> None:
    call_procedure("sp_cancel_appointment", [appointment_id])
