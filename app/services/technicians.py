from werkzeug.security import generate_password_hash

from ..db import execute, insert_returning_id, query_all, query_one, transactional
from ..errors import NotFound
from ..validation import Validator

SKILL_LEVELS = ("JUNIOR", "INTERMEDIATE", "SENIOR")
AVAILABILITY = ("AVAILABLE", "BUSY", "OFF_DUTY", "ON_LEAVE")


def list_technicians() -> list[dict]:
    return query_all("SELECT * FROM v_technician_workload ORDER BY is_active DESC, full_name")


def get_technician(technician_id: int) -> dict:
    row = query_one(
        """SELECT w.*, t.hire_date,
                  (SELECT ROUND(AVG(customer_rating), 2) FROM service_history sh
                    WHERE sh.technician_id = w.technician_id) AS avg_rating,
                  (SELECT ROUND(SUM(labor_hours), 1) FROM service_history sh
                    WHERE sh.technician_id = w.technician_id) AS total_hours
             FROM v_technician_workload w
             JOIN technicians t ON t.technician_id = w.technician_id
            WHERE w.technician_id = :id""",
        {"id": technician_id},
    )
    if not row:
        raise NotFound("Technician not found.")
    return row


def technician_jobs(technician_id: int, open_only: bool = True) -> list[dict]:
    sql = "SELECT * FROM v_work_order_details WHERE technician_id = :id"
    if open_only:
        sql += " AND status IN ('ASSIGNED', 'SCHEDULED', 'IN_PROGRESS', 'ON_HOLD')"
    sql += " ORDER BY DECODE(status, 'IN_PROGRESS', 1, 'SCHEDULED', 2, 'ASSIGNED', 3, 4), next_visit NULLS LAST"
    return query_all(sql, {"id": technician_id})


def assignable_options() -> list[dict]:
    """Active technicians who can take work, least-loaded first."""
    return query_all(
        """SELECT technician_id, full_name, specialization, availability, open_jobs
             FROM v_technician_workload
            WHERE is_active = 'Y' AND availability IN ('AVAILABLE', 'BUSY')
            ORDER BY DECODE(availability, 'AVAILABLE', 0, 1), open_jobs, full_name"""
    )


def all_options() -> list[dict]:
    return query_all("SELECT technician_id, full_name FROM v_technician_workload ORDER BY full_name")


def _validate_profile(v: Validator) -> None:
    v.text("full_name", "Full name", required=True, max_len=100)
    v.text("specialization", "Specialization", required=True, max_len=100)
    v.choice("skill_level", "Skill level", SKILL_LEVELS, default="INTERMEDIATE")
    v.number("hourly_rate", "Hourly rate", required=True, min_value=1, max_value=999999)
    v.phone("phone")
    v.choice("availability", "Availability", AVAILABILITY, default="AVAILABLE")


@transactional
def create_technician(form) -> int:
    """Create the login (USERS) and the technician profile in one transaction."""
    v = Validator(form)
    _validate_profile(v)
    v.email("email", required=True)
    v.password("password")
    v.date("hire_date", "Hire date")
    data = v.raise_if_errors()

    user_id = insert_returning_id(
        """INSERT INTO users (full_name, email, password_hash, user_role)
           VALUES (:full_name, :email, :pw, 'TECHNICIAN')
           RETURNING user_id INTO :new_id""",
        {"full_name": data["full_name"], "email": data["email"], "pw": generate_password_hash(data["password"])},
    )
    return insert_returning_id(
        """INSERT INTO technicians (user_id, specialization, skill_level, hourly_rate, phone, availability, hire_date)
           VALUES (:user_id, :specialization, :skill_level, :hourly_rate, :phone, :availability,
                   NVL(:hire_date, TRUNC(SYSDATE)))
           RETURNING technician_id INTO :new_id""",
        {"user_id": user_id, **{k: data[k] for k in
                                ("specialization", "skill_level", "hourly_rate", "phone", "availability", "hire_date")}},
    )


@transactional
def update_technician(technician_id: int, form) -> None:
    tech = get_technician(technician_id)
    v = Validator(form)
    _validate_profile(v)
    data = v.raise_if_errors()
    execute(
        """UPDATE technicians
              SET specialization = :specialization, skill_level = :skill_level, hourly_rate = :hourly_rate,
                  phone = :phone, availability = :availability
            WHERE technician_id = :id""",
        {**{k: data[k] for k in ("specialization", "skill_level", "hourly_rate", "phone", "availability")},
         "id": technician_id},
    )
    execute("UPDATE users SET full_name = :n WHERE user_id = :u", {"n": data["full_name"], "u": tech["user_id"]})


@transactional
def set_availability(technician_id: int, availability: str) -> None:
    v = Validator({"availability": availability})
    v.choice("availability", "Availability", AVAILABILITY)
    v.raise_if_errors()
    if execute(
        "UPDATE technicians SET availability = :a WHERE technician_id = :id",
        {"a": availability, "id": technician_id},
    ) == 0:
        raise NotFound("Technician not found.")
