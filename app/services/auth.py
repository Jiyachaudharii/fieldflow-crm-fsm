from werkzeug.security import check_password_hash, generate_password_hash

from ..db import execute, query_one, transactional
from ..errors import AppError
from ..validation import Validator

# Used to keep response time similar whether or not the email exists
_DUMMY_HASH = generate_password_hash("not-a-real-password-0")


def authenticate(email: str, password: str) -> dict | None:
    email = (email or "").strip().lower()
    user = query_one(
        """SELECT u.user_id, u.full_name, u.email, u.password_hash, u.user_role,
                  u.is_active, t.technician_id
             FROM users u
             LEFT JOIN technicians t ON t.user_id = u.user_id
            WHERE u.email = :email""",
        {"email": email},
    )
    if user is None:
        check_password_hash(_DUMMY_HASH, password or "")
        return None
    if not check_password_hash(user["password_hash"], password or ""):
        return None
    if user["is_active"] != "Y":
        raise AppError("This account has been deactivated. Please contact an administrator.")
    _record_login(user["user_id"])
    return user


@transactional
def _record_login(user_id: int) -> None:
    execute("UPDATE users SET last_login_at = SYSTIMESTAMP WHERE user_id = :id", {"id": user_id})


@transactional
def change_password(user_id: int, form) -> None:
    v = Validator(form)
    v.text("current_password", "Current password", required=True, max_len=200)
    new = v.password("new_password", "New password")
    if new and form.get("confirm_password") != new:
        v.add_error("confirm_password", "Passwords do not match.")
    v.raise_if_errors()

    row = query_one("SELECT password_hash FROM users WHERE user_id = :id", {"id": user_id})
    if not row or not check_password_hash(row["password_hash"], form.get("current_password", "")):
        raise AppError("Your current password is incorrect.")
    execute(
        "UPDATE users SET password_hash = :h WHERE user_id = :id",
        {"h": generate_password_hash(new), "id": user_id},
    )
