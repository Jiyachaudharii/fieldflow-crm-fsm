from ..db import execute, query_all, query_one, transactional
from ..errors import AppError, NotFound
from ..validation import Validator
from . import customers as customer_service

LEAD_SOURCES = ("WEBSITE", "REFERRAL", "PHONE", "EMAIL", "WALK_IN", "EVENT", "OTHER")
LEAD_STATUSES = ("NEW", "CONTACTED", "QUALIFIED", "CONVERTED", "LOST")
EDITABLE_STATUSES = ("NEW", "CONTACTED", "QUALIFIED", "LOST")


def list_leads(status: str | None = None, q: str | None = None) -> list[dict]:
    sql = """SELECT l.*, u.full_name AS owner_name, c.customer_name
               FROM leads l
               LEFT JOIN users u ON u.user_id = l.owner_user_id
               LEFT JOIN customers c ON c.customer_id = l.customer_id
              WHERE 1 = 1"""
    params = {}
    if status in LEAD_STATUSES:
        sql += " AND l.status = :status"
        params["status"] = status
    if q:
        sql += """ AND (UPPER(l.contact_name) LIKE :q OR UPPER(NVL(l.company_name, ' ')) LIKE :q
                   OR UPPER(NVL(l.email, ' ')) LIKE :q)"""
        params["q"] = f"%{q.strip().upper()}%"
    sql += """ ORDER BY DECODE(l.status, 'QUALIFIED', 1, 'CONTACTED', 2, 'NEW', 3, 'CONVERTED', 4, 5),
                        l.created_at DESC"""
    return query_all(sql, params)


def pipeline_summary() -> list[dict]:
    """Count and value per stage, including empty stages."""
    rows = query_all(
        "SELECT status, COUNT(*) AS cnt, SUM(estimated_value) AS value FROM leads GROUP BY status"
    )
    by_status = {r["status"]: r for r in rows}
    return [
        {"status": s, "cnt": by_status.get(s, {}).get("cnt", 0), "value": by_status.get(s, {}).get("value") or 0}
        for s in LEAD_STATUSES
    ]


def get_lead(lead_id: int) -> dict:
    row = query_one("SELECT * FROM leads WHERE lead_id = :id", {"id": lead_id})
    if not row:
        raise NotFound("Lead not found.")
    return row


def owner_options() -> list[dict]:
    return query_all(
        """SELECT user_id, full_name FROM users
            WHERE user_role IN ('ADMIN', 'DISPATCHER') AND is_active = 'Y'
            ORDER BY full_name"""
    )


def _validate(form) -> dict:
    v = Validator(form)
    v.text("contact_name", "Contact name", required=True, max_len=100)
    v.text("company_name", "Company", max_len=150)
    email = v.email("email")
    phone = v.phone("phone")
    if not email and not phone and "email" not in v.errors and "phone" not in v.errors:
        v.add_error("email", "Provide an email address or a phone number.")
    v.choice("source", "Source", LEAD_SOURCES)
    v.choice("status", "Status", EDITABLE_STATUSES, default="NEW")
    v.number("estimated_value", "Estimated value", min_value=0, max_value=99999999)
    v.number("owner_user_id", "Owner", integer=True)
    v.text("notes", "Notes", max_len=1000)
    data = v.raise_if_errors()
    data["estimated_value"] = data["estimated_value"] or 0
    return data


_FIELDS = ("contact_name", "company_name", "email", "phone", "source", "status",
           "estimated_value", "owner_user_id", "notes")


@transactional
def create_lead(form) -> None:
    data = _validate(form)
    execute(
        f"INSERT INTO leads ({', '.join(_FIELDS)}) VALUES ({', '.join(':' + f for f in _FIELDS)})",
        {f: data[f] for f in _FIELDS},
    )


@transactional
def update_lead(lead_id: int, form) -> None:
    if get_lead(lead_id)["status"] == "CONVERTED":
        raise AppError("Converted leads cannot be edited.")
    data = _validate(form)
    sets = ", ".join(f"{f} = :{f}" for f in _FIELDS)
    execute(f"UPDATE leads SET {sets} WHERE lead_id = :id", {**{f: data[f] for f in _FIELDS}, "id": lead_id})


@transactional
def convert_lead(lead_id: int, form, user_id: int) -> int:
    """Create a customer from the lead and mark the lead CONVERTED - one transaction."""
    lead = get_lead(lead_id)
    if lead["status"] in ("CONVERTED", "LOST"):
        raise AppError(f"A {lead['status'].lower()} lead cannot be converted.")
    data = customer_service.validate(form)
    customer_id = customer_service._insert(data, user_id)
    execute(
        "UPDATE leads SET status = 'CONVERTED', customer_id = :cid WHERE lead_id = :id",
        {"cid": customer_id, "id": lead_id},
    )
    return customer_id
