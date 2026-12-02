"""Route handlers (one blueprint per module). They parse requests, call
services, and render templates - no SQL lives here."""
from flask import flash, request

from ..errors import AppError, ValidationError


def page_arg() -> int:
    return request.args.get("page", 1, type=int) or 1


def handle_form_error(err: AppError) -> dict:
    """Flash the error and return field errors for the template."""
    flash(err.message, "danger")
    return err.errors if isinstance(err, ValidationError) else {}
