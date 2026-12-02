"""Application exceptions and translation of Oracle errors into user-friendly messages."""
import re

import oracledb


class AppError(Exception):
    """An error whose message is safe to show to the user."""

    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """Form validation failed. `errors` maps field name -> message."""

    def __init__(self, errors: dict):
        super().__init__("Please fix the highlighted fields.")
        self.errors = errors


class NotFound(AppError):
    status_code = 404


class Forbidden(AppError):
    status_code = 403


# Friendly messages for named constraints (see database/01 and 02 scripts)
CONSTRAINT_MESSAGES = {
    "UQ_USERS_EMAIL": "A user with this email address already exists.",
    "UQ_CUSTOMERS_EMAIL": "Another customer already uses this email address.",
    "UQ_TECHNICIANS_USER": "This user already has a technician profile.",
    "UX_WO_ACTIVE_REQUEST": "This service request already has an active work order.",
    "UQ_HISTORY_WO": "This work order already has a service history record.",
    "FK_REQUESTS_CUSTOMER": "This customer has service requests, so it cannot be deleted.",
    "FK_LEADS_CUSTOMER": "This customer was created from a lead, so it cannot be deleted.",
    "FK_INTERACTIONS_USER": "This user has logged interactions, so it cannot be deleted.",
    "CK_APPT_WINDOW": "The appointment must end after it starts.",
    "CK_APPT_MAX_LENGTH": "A single appointment cannot be longer than 12 hours.",
    "CK_LEADS_CONTACT": "A lead needs at least an email address or a phone number.",
    "CK_USERS_EMAIL": "Please enter a valid, lowercase email address.",
    "CK_CUSTOMERS_EMAIL": "Please enter a valid email address.",
    "CK_WO_TECH_NEEDED": "Assign a technician before moving the work order forward.",
}

GENERIC_MESSAGES = {
    1: "That value is already in use.",
    1400: "A required field is missing.",
    2290: "One of the values is not allowed.",
    2291: "A related record does not exist.",
    2292: "This record is still referenced by other records, so it cannot be deleted.",
    12899: "One of the values is too long.",
}


def is_connection_error(exc: Exception) -> bool:
    return isinstance(exc, (oracledb.OperationalError, oracledb.InterfaceError))


def translate_db_error(exc: oracledb.DatabaseError) -> str:
    """Convert an Oracle exception into a message that is safe to show users."""
    err = exc.args[0] if exc.args else None
    code = getattr(err, "code", None)
    message = getattr(err, "message", str(exc)) or ""
    first_line = message.splitlines()[0] if message else ""

    # RAISE_APPLICATION_ERROR from our triggers/procedures: message is user-facing
    if code and 20000 <= code <= 20999:
        return re.sub(r"^ORA-\d+:\s*", "", first_line)

    match = re.search(r"\(\w+\.(\w+)\)", first_line)
    if match and match.group(1) in CONSTRAINT_MESSAGES:
        return CONSTRAINT_MESSAGES[match.group(1)]

    return GENERIC_MESSAGES.get(code, "The database could not save this change.")
