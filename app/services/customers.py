from ..db import execute, insert_returning_id, paginate, query_all, query_one, transactional
from ..errors import NotFound
from ..validation import Validator, postal_code, state_code

CUSTOMER_TYPES = ("BUSINESS", "RESIDENTIAL")


def list_customers(q: str | None = None, customer_type: str | None = None, page: int = 1):
    sql = "SELECT * FROM v_customer_summary WHERE 1 = 1"
    params = {}
    if q:
        sql += """ AND (UPPER(customer_name) LIKE :q OR UPPER(NVL(contact_name, ' ')) LIKE :q
                   OR UPPER(NVL(email, ' ')) LIKE :q OR phone LIKE :q OR UPPER(city) LIKE :q)"""
        params["q"] = f"%{q.strip().upper()}%"
    if customer_type in CUSTOMER_TYPES:
        sql += " AND customer_type = :ctype"
        params["ctype"] = customer_type
    sql += " ORDER BY customer_name"
    return paginate(sql, params, page)


def get_customer(customer_id: int) -> dict:
    row = query_one(
        """SELECT c.*, u.full_name AS created_by_name, s.total_requests, s.open_requests,
                  s.lifetime_value, s.last_service_at
             FROM customers c
             JOIN v_customer_summary s ON s.customer_id = c.customer_id
             LEFT JOIN users u ON u.user_id = c.created_by
            WHERE c.customer_id = :id""",
        {"id": customer_id},
    )
    if not row:
        raise NotFound("Customer not found.")
    return row


def customer_requests(customer_id: int) -> list[dict]:
    return query_all(
        """SELECT sr.request_id, sr.title, sr.priority, sr.status, sr.created_at,
                  wo.work_order_id, wo.status AS wo_status
             FROM service_requests sr
             LEFT JOIN work_orders wo
                    ON wo.request_id = sr.request_id AND wo.status <> 'CANCELLED'
            WHERE sr.customer_id = :id
            ORDER BY sr.created_at DESC""",
        {"id": customer_id},
    )


def customer_history(customer_id: int) -> list[dict]:
    return query_all(
        "SELECT * FROM v_service_history_details WHERE customer_id = :id ORDER BY completed_at DESC",
        {"id": customer_id},
    )


def customer_interactions(customer_id: int) -> list[dict]:
    return query_all(
        """SELECT i.*, u.full_name AS user_name
             FROM interactions i JOIN users u ON u.user_id = i.user_id
            WHERE i.customer_id = :id
            ORDER BY i.interaction_at DESC""",
        {"id": customer_id},
    )


def customer_options() -> list[dict]:
    return query_all("SELECT customer_id, customer_name, city FROM customers ORDER BY customer_name")


def validate(form) -> dict:
    v = Validator(form)
    v.text("customer_name", "Customer name", required=True, max_len=150)
    v.choice("customer_type", "Customer type", CUSTOMER_TYPES, default="BUSINESS")
    v.text("contact_name", "Contact name", max_len=100)
    v.email("email")
    v.phone("phone", required=True)
    v.text("address_line", "Street address", required=True, max_len=200)
    v.text("city", "City", required=True, max_len=80)
    state_code(v)
    postal_code(v)
    v.text("notes", "Notes", max_len=1000)
    return v.raise_if_errors()


_FIELDS = ("customer_name", "customer_type", "contact_name", "email", "phone",
           "address_line", "city", "state_code", "postal_code", "notes")


def _insert(data: dict, user_id: int) -> int:
    return insert_returning_id(
        f"""INSERT INTO customers ({', '.join(_FIELDS)}, created_by)
            VALUES ({', '.join(':' + f for f in _FIELDS)}, :created_by)
            RETURNING customer_id INTO :new_id""",
        {**{f: data[f] for f in _FIELDS}, "created_by": user_id},
    )


@transactional
def create_customer(form, user_id: int) -> int:
    return _insert(validate(form), user_id)


@transactional
def update_customer(customer_id: int, form) -> None:
    data = validate(form)
    sets = ", ".join(f"{f} = :{f}" for f in _FIELDS)
    if execute(f"UPDATE customers SET {sets} WHERE customer_id = :id",
               {**{f: data[f] for f in _FIELDS}, "id": customer_id}) == 0:
        raise NotFound("Customer not found.")


@transactional
def delete_customer(customer_id: int) -> None:
    # FK_REQUESTS_CUSTOMER blocks deleting customers that have service requests
    if execute("DELETE FROM customers WHERE customer_id = :id", {"id": customer_id}) == 0:
        raise NotFound("Customer not found.")
