"""Shared fixtures. These are integration tests: they run against the real
Oracle database configured in .env (seeded with database/run_all.sql).
They are skipped automatically if the database is unreachable."""
import os
import re
import uuid

import oracledb
import pytest
from dotenv import load_dotenv

load_dotenv()

DEMO_PASSWORD = "FieldFlow2026!"


def _connect():
    return oracledb.connect(user=os.environ["ORACLE_USER"], password=os.environ["ORACLE_PASSWORD"],
                            dsn=os.environ.get("ORACLE_DSN", "localhost:1521/FREEPDB1"))


@pytest.fixture(scope="session")
def db_available():
    try:
        conn = _connect()
        conn.close()
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"Oracle database not reachable: {exc}")


@pytest.fixture
def conn(db_available):
    """A raw connection; everything is rolled back after the test."""
    c = _connect()
    c.client_identifier = "pytest"
    yield c
    c.rollback()
    c.close()


@pytest.fixture(scope="session")
def app(db_available):
    from app import create_app
    return create_app({"TESTING": True})


@pytest.fixture
def tag():
    """Unique marker so test-created rows can be found and removed."""
    return f"PYTEST-{uuid.uuid4().hex[:8]}"


@pytest.fixture
def cleanup(db_available, tag):
    """Deletes any customers (and their dependent rows) created with `tag`."""
    yield
    c = _connect()
    cur = c.cursor()
    ids = [r[0] for r in cur.execute("SELECT customer_id FROM customers WHERE customer_name LIKE :t", t=f"%{tag}%")]
    for cid in ids:
        wo_sub = "SELECT wo.work_order_id FROM work_orders wo JOIN service_requests sr ON sr.request_id = wo.request_id WHERE sr.customer_id = :c"
        cur.execute(f"DELETE FROM status_audit WHERE work_order_id IN ({wo_sub})", c=cid)
        cur.execute(f"DELETE FROM service_history WHERE work_order_id IN ({wo_sub})", c=cid)
        cur.execute(f"DELETE FROM appointments WHERE work_order_id IN ({wo_sub})", c=cid)
        cur.execute(f"DELETE FROM work_orders WHERE work_order_id IN ({wo_sub})", c=cid)
        cur.execute("DELETE FROM service_requests WHERE customer_id = :c", c=cid)
        cur.execute("UPDATE leads SET status = 'NEW', customer_id = NULL WHERE customer_id = :c", c=cid)
        cur.execute("DELETE FROM customers WHERE customer_id = :c", c=cid)
    cur.execute("DELETE FROM leads WHERE contact_name LIKE :t", t=f"%{tag}%")
    c.commit()
    c.close()


class Browser:
    """Thin wrapper around the Flask test client that handles CSRF tokens."""

    def __init__(self, app):
        self.client = app.test_client()
        self.token = None

    def get(self, url, **kw):
        resp = self.client.get(url, **kw)
        m = re.search(rb'name="csrf_token" value="([^"]+)"', resp.data)
        if m:
            self.token = m.group(1).decode()
        return resp

    def post(self, url, data=None, **kw):
        if self.token is None:
            self.get("/login")
        return self.client.post(url, data={**(data or {}), "csrf_token": self.token}, **kw)

    def login(self, email, password=DEMO_PASSWORD):
        self.get("/login")
        resp = self.post("/login", {"email": email, "password": password})
        self.get("/dashboard")  # refresh token for the new session
        return resp


@pytest.fixture
def browser(app):
    return lambda: Browser(app)
