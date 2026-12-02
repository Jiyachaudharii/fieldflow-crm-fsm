from ..db import execute, paginate, transactional
from ..validation import Validator

INTERACTION_TYPES = ("CALL", "EMAIL", "MEETING", "SITE_VISIT", "NOTE")


def list_interactions(interaction_type: str | None = None, q: str | None = None, page: int = 1):
    sql = """SELECT i.*, c.customer_name, u.full_name AS user_name
               FROM interactions i
               JOIN customers c ON c.customer_id = i.customer_id
               JOIN users u     ON u.user_id     = i.user_id
              WHERE 1 = 1"""
    params = {}
    if interaction_type in INTERACTION_TYPES:
        sql += " AND i.interaction_type = :itype"
        params["itype"] = interaction_type
    if q:
        sql += " AND (UPPER(c.customer_name) LIKE :q OR UPPER(i.subject) LIKE :q)"
        params["q"] = f"%{q.strip().upper()}%"
    sql += " ORDER BY i.interaction_at DESC"
    return paginate(sql, params, page)


@transactional
def create_interaction(form, user_id: int) -> int:
    v = Validator(form)
    customer_id = v.number("customer_id", "Customer", required=True, integer=True)
    v.choice("interaction_type", "Type", INTERACTION_TYPES)
    v.text("subject", "Subject", required=True, max_len=200)
    v.text("notes", "Notes", max_len=2000)
    data = v.raise_if_errors()
    execute(
        """INSERT INTO interactions (customer_id, user_id, interaction_type, subject, notes)
           VALUES (:customer_id, :user_id, :interaction_type, :subject, :notes)""",
        {**data, "user_id": user_id},
    )
    return customer_id
