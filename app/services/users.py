from werkzeug.security import generate_password_hash

from ..db import execute, query_all, query_one, transactional
from ..errors import AppError, NotFound
from ..validation import Validator

ROLES = ("ADMIN", "DISPATCHER", "TECHNICIAN")
OFFICE_ROLES = ("ADMIN", "DISPATCHER")


def list_users() -> list[dict]:
    return query_all(
        """SELECT u.user_id, u.full_name, u.email, u.user_role, u.is_active, u.last_login_at, u.created_at,
                  t.technician_id
             FROM users u LEFT JOIN technicians t ON t.user_id = u.user_id
            ORDER BY DECODE(u.user_role, 'ADMIN', 1, 'DISPATCHER', 2, 3), u.full_name"""
    )


def get_user(user_id: int) -> dict:
    row = query_one("SELECT * FROM users WHERE user_id = :id", {"id": user_id})
    if not row:
        raise NotFound("User not found.")
    return row


@transactional
def create_user(form) -> None:
    """Office users only - technicians are created from the Technicians page so
    they always get a technician profile."""
    v = Validator(form)
    v.text("full_name", "Full name", required=True, max_len=100)
    v.email("email", required=True)
    v.choice("user_role", "Role", OFFICE_ROLES)
    v.password("password")
    data = v.raise_if_errors()
    execute(
        "INSERT INTO users (full_name, email, password_hash, user_role) VALUES (:n, :e, :h, :r)",
        {"n": data["full_name"], "e": data["email"], "h": generate_password_hash(data["password"]),
         "r": data["user_role"]},
    )


@transactional
def update_user(user_id: int, form, acting_user_id: int) -> None:
    user = get_user(user_id)
    v = Validator(form)
    v.text("full_name", "Full name", required=True, max_len=100)
    v.email("email", required=True)
    if user["user_role"] == "TECHNICIAN":
        role = "TECHNICIAN"
    else:
        role = v.choice("user_role", "Role", OFFICE_ROLES)
    active = "Y" if form.get("is_active") == "Y" else "N"
    password = v.password("password", "New password", required=False)
    data = v.raise_if_errors()

    if user_id == acting_user_id and (active == "N" or role != "ADMIN"):
        raise AppError("You cannot deactivate or demote your own account.")

    execute(
        """UPDATE users SET full_name = :n, email = :e, user_role = :r, is_active = :a
            WHERE user_id = :id""",
        {"n": data["full_name"], "e": data["email"], "r": role, "a": active, "id": user_id},
    )
    if password:
        execute("UPDATE users SET password_hash = :h WHERE user_id = :id",
                {"h": generate_password_hash(password), "id": user_id})
