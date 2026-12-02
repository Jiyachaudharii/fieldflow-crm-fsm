"""Server-side form validation. Every service validates input here before it
reaches Oracle; the database constraints are a second line of defence."""
import re
from datetime import date, datetime

from .errors import ValidationError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9()+\-.\s]{7,30}$")
POSTAL_RE = re.compile(r"^\d{5}(-\d{4})?$")
STATE_RE = re.compile(r"^[A-Za-z]{2}$")


class Validator:
    def __init__(self, data):
        self.data = data or {}
        self.errors: dict[str, str] = {}
        self.cleaned: dict = {}

    def _raw(self, name):
        value = self.data.get(name)
        return value.strip() if isinstance(value, str) else value

    def _set(self, name, value):
        self.cleaned[name] = value
        return value

    def text(self, name, label, required=False, max_len=200, min_len=0):
        value = self._raw(name) or ""
        if not value:
            if required:
                self.errors[name] = f"{label} is required."
            return self._set(name, None)
        if len(value) < min_len:
            self.errors[name] = f"{label} must be at least {min_len} characters."
        elif len(value) > max_len:
            self.errors[name] = f"{label} must be {max_len} characters or fewer."
        return self._set(name, value)

    def email(self, name, label="Email", required=False):
        value = self.text(name, label, required=required, max_len=150)
        if value:
            value = value.lower()
            if not EMAIL_RE.match(value):
                self.errors[name] = "Please enter a valid email address."
        return self._set(name, value)

    def phone(self, name, label="Phone", required=False):
        value = self.text(name, label, required=required, max_len=30)
        if value and not PHONE_RE.match(value):
            self.errors[name] = "Please enter a valid phone number."
        return value

    def pattern(self, name, label, regex, message, required=False, max_len=50, transform=None):
        value = self.text(name, label, required=required, max_len=max_len)
        if value:
            if transform:
                value = transform(value)
            if not regex.match(value):
                self.errors[name] = message
        return self._set(name, value)

    def choice(self, name, label, choices, required=True, default=None):
        value = self._raw(name) or default
        if not value:
            if required:
                self.errors[name] = f"Please choose a {label.lower()}."
            return self._set(name, None)
        if value not in choices:
            self.errors[name] = f"Invalid {label.lower()}."
        return self._set(name, value)

    def number(self, name, label, required=False, min_value=None, max_value=None, integer=False):
        raw = self._raw(name)
        if raw in (None, ""):
            if required:
                self.errors[name] = f"{label} is required."
            return self._set(name, None)
        try:
            value = int(raw) if integer else round(float(str(raw).replace(",", "").replace("$", "")), 2)
        except ValueError:
            self.errors[name] = f"{label} must be a {'whole ' if integer else ''}number."
            return self._set(name, None)
        if min_value is not None and value < min_value:
            self.errors[name] = f"{label} must be at least {min_value}."
        elif max_value is not None and value > max_value:
            self.errors[name] = f"{label} must be at most {max_value}."
        return self._set(name, value)

    def datetime_local(self, name, label, required=True):
        """Parse an <input type="datetime-local"> value (YYYY-MM-DDTHH:MM)."""
        raw = self._raw(name)
        if not raw:
            if required:
                self.errors[name] = f"{label} is required."
            return self._set(name, None)
        try:
            return self._set(name, datetime.strptime(raw, "%Y-%m-%dT%H:%M"))
        except ValueError:
            self.errors[name] = f"{label} is not a valid date and time."
            return self._set(name, None)

    def date(self, name, label, required=False):
        raw = self._raw(name)
        if not raw:
            if required:
                self.errors[name] = f"{label} is required."
            return self._set(name, None)
        try:
            return self._set(name, date.fromisoformat(raw))
        except ValueError:
            self.errors[name] = f"{label} is not a valid date."
            return self._set(name, None)

    def password(self, name, label="Password", required=True, min_len=8):
        value = self.data.get(name) or ""
        if not value:
            if required:
                self.errors[name] = f"{label} is required."
            return self._set(name, None)
        if len(value) < min_len:
            self.errors[name] = f"{label} must be at least {min_len} characters."
        elif not (re.search(r"[A-Za-z]", value) and re.search(r"\d", value)):
            self.errors[name] = f"{label} must contain letters and numbers."
        return self._set(name, value)

    def add_error(self, name, message):
        self.errors[name] = message

    def raise_if_errors(self):
        if self.errors:
            raise ValidationError(self.errors)
        return self.cleaned


def state_code(v: Validator, name="state_code"):
    return v.pattern(name, "State", STATE_RE, "Use a 2-letter state code (e.g. NJ).",
                     required=True, max_len=2, transform=str.upper)


def postal_code(v: Validator, name="postal_code"):
    return v.pattern(name, "ZIP code", POSTAL_RE, "Use a 5-digit ZIP code (e.g. 07601).",
                     required=True, max_len=10)
