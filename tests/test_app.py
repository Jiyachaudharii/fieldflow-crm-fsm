"""Application tests through the Flask test client (real Oracle behind it).
Rows created here are tagged and removed by the `cleanup` fixture."""
import re
from datetime import datetime, timedelta

import oracledb
import pytest

from tests.conftest import _connect


def last_id(resp, pattern):
    m = re.search(pattern, resp.headers.get("Location", ""))
    assert m, f"unexpected redirect: {resp.status_code} {resp.headers.get('Location')}"
    return int(m.group(1))


def kpi(name):
    c = _connect()
    try:
        return c.cursor().execute(f"SELECT {name} FROM v_dashboard_kpis").fetchone()[0]
    finally:
        c.close()


# ------------------------------------------------------------------ auth
def test_login_page_and_bad_password(browser):
    b = browser()
    assert b.get("/login").status_code == 200
    resp = b.post("/login", {"email": "admin@fieldflow.demo", "password": "wrong"})
    assert resp.status_code == 401
    assert b"Invalid email or password" in resp.data


def test_protected_pages_redirect_to_login(browser):
    resp = browser().get("/customers/")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_csrf_is_enforced(app):
    client = app.test_client()
    resp = client.post("/login", data={"email": "admin@fieldflow.demo", "password": "FieldFlow2026!"})
    assert resp.status_code == 400


def test_logout(browser):
    b = browser()
    b.login("admin@fieldflow.demo")
    assert b.post("/logout").status_code == 302
    assert b.get("/dashboard").status_code == 302


@pytest.mark.parametrize("email,path,expected", [
    ("tech@fieldflow.demo", "/customers/", 403),
    ("tech@fieldflow.demo", "/reports/", 403),
    ("tech@fieldflow.demo", "/users/", 403),
    ("dispatch@fieldflow.demo", "/users/", 403),
    ("dispatch@fieldflow.demo", "/reports/", 200),
    ("admin@fieldflow.demo", "/users/", 200),
])
def test_role_based_access(browser, email, path, expected):
    b = browser()
    b.login(email)
    assert b.get(path).status_code == expected


def test_technician_cannot_open_another_technicians_job(browser):
    c = _connect()
    other = c.cursor().execute("""
        SELECT MIN(wo.work_order_id) FROM work_orders wo JOIN technicians t ON t.technician_id = wo.technician_id
          JOIN users u ON u.user_id = t.user_id WHERE u.email <> 'tech@fieldflow.demo'""").fetchone()[0]
    c.close()
    b = browser()
    b.login("tech@fieldflow.demo")
    assert b.get(f"/work-orders/{other}").status_code == 403


# ------------------------------------------------------------- validation
def test_customer_validation_errors_are_shown(browser):
    b = browser()
    b.login("admin@fieldflow.demo")
    resp = b.post("/customers/new", {"customer_name": "", "phone": "abc", "state_code": "New Jersey", "postal_code": "1"})
    assert resp.status_code == 200
    for msg in (b"Customer / business name", b"Please enter a valid phone number", b"2-letter state", b"5-digit ZIP"):
        assert msg in resp.data


# ------------------------------------------------------------ end to end
def test_complete_business_workflow(browser, tag, cleanup):
    """The main demo scenario from the project brief, steps 1-12."""
    completed_before = kpi("completed_work_orders")
    customers_before = kpi("total_customers")

    # 1-2. Admin logs in and creates a customer
    admin = browser()
    admin.login("admin@fieldflow.demo")
    resp = admin.post("/customers/new", {
        "customer_name": f"{tag} Coffee Roasters", "customer_type": "BUSINESS", "contact_name": "Pat Lee",
        "email": f"{tag.lower()}@roasters.example", "phone": "(201) 555-0199", "address_line": "5 Test St",
        "city": "Hackensack", "state_code": "nj", "postal_code": "07601"})
    customer_id = last_id(resp, r"/customers/(\d+)")
    assert kpi("total_customers") == customers_before + 1

    # 3. Dispatcher logs a service request
    disp = browser()
    disp.login("dispatch@fieldflow.demo")
    resp = disp.post("/requests/new", {"customer_id": customer_id, "title": "Espresso bar POS offline",
                                       "description": "Point-of-sale terminal cannot reach the network.",
                                       "priority": "HIGH", "channel": "PHONE"})
    request_id = last_id(resp, r"/requests/(\d+)")

    # 4. Convert it into a work order (sp_create_work_order)
    resp = disp.post(f"/requests/{request_id}/work-order", {"estimated_cost": "250"})
    wo_id = last_id(resp, r"/work-orders/(\d+)")

    # 5. Assign the demo technician (sp_assign_technician)
    c = _connect()
    tech_id = c.cursor().execute("""SELECT t.technician_id FROM technicians t JOIN users u ON u.user_id = t.user_id
                                     WHERE u.email = 'tech@fieldflow.demo'""").fetchone()[0]
    c.close()
    disp.post(f"/work-orders/{wo_id}/assign", {"technician_id": tech_id})

    # 6. Schedule a visit far in the future (sp_schedule_appointment)
    start = (datetime.now() + timedelta(days=90)).replace(hour=14, minute=0, second=0, microsecond=0)
    fmt = "%Y-%m-%dT%H:%M"
    disp.post(f"/appointments/schedule/{wo_id}", {"scheduled_start": start.strftime(fmt),
                                                  "scheduled_end": (start + timedelta(hours=2)).strftime(fmt)})
    # an overlapping visit for the same technician is refused by the trigger
    resp = disp.post(f"/appointments/schedule/{wo_id}", {"scheduled_start": (start + timedelta(hours=1)).strftime(fmt),
                                                         "scheduled_end": (start + timedelta(hours=3)).strftime(fmt)},
                     follow_redirects=True)
    assert b"already has an appointment that overlaps" in resp.data

    # 7-8. Technician sees the job and starts it
    tech = browser()
    tech.login("tech@fieldflow.demo")
    assert b"Espresso bar POS offline" in tech.get("/work-orders/").data
    tech.post(f"/work-orders/{wo_id}/status", {"status": "IN_PROGRESS"})

    # a technician cannot cancel
    resp = tech.post(f"/work-orders/{wo_id}/status", {"status": "CANCELLED"}, follow_redirects=True)
    assert b"not allowed" in resp.data

    # 10-11. Technician completes the job with a summary (sp_complete_work_order)
    resp = tech.post(f"/work-orders/{wo_id}/complete", {"work_summary": "Replaced failed PoE switch port; POS online.",
                                                        "actual_cost": "265.50", "labor_hours": "1.5",
                                                        "customer_rating": "5"}, follow_redirects=True)
    assert b"Job completed" in resp.data

    # 9 + 11. Audit trail and service history were written by the database
    c = _connect()
    cur = c.cursor()
    trail = cur.execute("SELECT new_status, changed_by FROM status_audit WHERE work_order_id = :w ORDER BY audit_id",
                        w=wo_id).fetchall()
    assert [t[0] for t in trail] == ["NEW", "ASSIGNED", "SCHEDULED", "IN_PROGRESS", "COMPLETED"]
    assert trail[0][1] == "dispatch@fieldflow.demo" and trail[-1][1] == "tech@fieldflow.demo"
    assert cur.execute("SELECT final_cost FROM service_history WHERE work_order_id = :w", w=wo_id).fetchone()[0] == 265.5
    assert cur.execute("SELECT status FROM service_requests WHERE request_id = :r", r=request_id).fetchone()[0] == "RESOLVED"
    c.close()

    # 12. Dashboard reflects it
    assert kpi("completed_work_orders") == completed_before + 1
    page = admin.get("/dashboard").data.decode()
    assert f"WO-{wo_id:05d}" in page


def test_lead_conversion_is_atomic(browser, tag, cleanup):
    b = browser()
    b.login("dispatch@fieldflow.demo")
    b.post("/leads/new", {"contact_name": f"{tag} Lead", "company_name": f"{tag} Studio",
                          "email": f"{tag.lower()}@studio.example", "source": "WEBSITE", "status": "NEW"})
    c = _connect()
    lead_id = c.cursor().execute("SELECT lead_id FROM leads WHERE contact_name = :n", n=f"{tag} Lead").fetchone()[0]

    # invalid customer form: nothing should be created and lead stays NEW
    resp = b.post(f"/leads/{lead_id}/convert", {"customer_name": f"{tag} Studio", "phone": "", "address_line": "",
                                                "city": "", "state_code": "", "postal_code": ""})
    assert resp.status_code == 200
    assert c.cursor().execute("SELECT status FROM leads WHERE lead_id = :l", l=lead_id).fetchone()[0] == "NEW"

    resp = b.post(f"/leads/{lead_id}/convert", {"customer_name": f"{tag} Studio", "customer_type": "BUSINESS",
                                                "phone": "(201) 555-0198", "address_line": "1 Main St",
                                                "city": "Teaneck", "state_code": "NJ", "postal_code": "07666"})
    customer_id = last_id(resp, r"/customers/(\d+)")
    status, linked = c.cursor().execute("SELECT status, customer_id FROM leads WHERE lead_id = :l", l=lead_id).fetchone()
    c.close()
    assert status == "CONVERTED" and linked == customer_id


def test_database_error_is_shown_as_friendly_message(browser, tag, cleanup):
    """Deleting a customer with requests is blocked by the FK and explained to the user."""
    b = browser()
    b.login("admin@fieldflow.demo")
    c = _connect()
    cid = c.cursor().execute("SELECT MIN(customer_id) FROM service_requests").fetchone()[0]
    c.close()
    resp = b.post(f"/customers/{cid}/delete", follow_redirects=True)
    assert b"has service requests, so it cannot be deleted" in resp.data
