"""Database-level tests: constraints, triggers, procedures and the cursor report.
Every test runs inside a transaction that is rolled back."""
from datetime import datetime, timedelta

import oracledb
import pytest


def ora_code(excinfo) -> int:
    return excinfo.value.args[0].code


def scalar(conn, sql, **binds):
    return conn.cursor().execute(sql, binds).fetchone()[0]


def new_request(conn, title="pytest request"):
    cur = conn.cursor()
    rid = cur.var(int)
    cust = scalar(conn, "SELECT MIN(customer_id) FROM customers")
    cur.execute("""INSERT INTO service_requests (customer_id, title, description, priority)
                   VALUES (:c, :t, 'created by pytest', 'HIGH') RETURNING request_id INTO :rid""",
                c=cust, t=title, rid=rid)
    return rid.getvalue()[0]


def available_techs(conn, n=2):
    rows = conn.cursor().execute("""
        SELECT t.technician_id FROM technicians t JOIN users u ON u.user_id = t.user_id
         WHERE t.availability = 'AVAILABLE' AND u.is_active = 'Y' ORDER BY t.technician_id""").fetchall()
    return [r[0] for r in rows[:n]]


def create_wo(conn, request_id, cost=100):
    cur = conn.cursor()
    out = cur.var(oracledb.NUMBER)
    cur.callproc("sp_create_work_order", [request_id, cost, None, out])
    return int(out.getvalue())


def schedule(conn, wo, start, hours=2):
    cur = conn.cursor()
    out = cur.var(oracledb.NUMBER)
    cur.callproc("sp_schedule_appointment", [wo, start, start + timedelta(hours=hours), None, None, out])
    return int(out.getvalue())


FUTURE = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=60)


# ---------------------------------------------------------------- schema
def test_all_ten_tables_exist(conn):
    tables = {r[0] for r in conn.cursor().execute("SELECT table_name FROM user_tables")}
    assert {"USERS", "CUSTOMERS", "LEADS", "INTERACTIONS", "TECHNICIANS", "SERVICE_REQUESTS",
            "WORK_ORDERS", "APPOINTMENTS", "SERVICE_HISTORY", "STATUS_AUDIT"} <= tables


def test_all_plsql_objects_are_valid(conn):
    invalid = conn.cursor().execute("SELECT object_name FROM user_objects WHERE status <> 'VALID'").fetchall()
    assert invalid == []


def test_check_constraint_rejects_bad_priority(conn):
    with pytest.raises(oracledb.IntegrityError) as e:
        conn.cursor().execute("""INSERT INTO service_requests (customer_id, title, description, priority)
                                 VALUES ((SELECT MIN(customer_id) FROM customers), 't', 'd', 'URGENT')""")
    assert ora_code(e) == 2290


def test_foreign_key_blocks_deleting_customer_with_requests(conn):
    with pytest.raises(oracledb.IntegrityError) as e:
        conn.cursor().execute("DELETE FROM customers WHERE customer_id = (SELECT MIN(customer_id) FROM service_requests)")
    assert ora_code(e) == 2292


def test_unique_email(conn):
    with pytest.raises(oracledb.IntegrityError) as e:
        conn.cursor().execute("""INSERT INTO users (full_name, email, password_hash, user_role)
                                 VALUES ('x', 'admin@fieldflow.demo', 'x', 'ADMIN')""")
    assert ora_code(e) == 1


# ------------------------------------------------------------- lifecycle
def test_full_lifecycle_procedures_and_triggers(conn):
    req = new_request(conn)
    wo = create_wo(conn, req)
    assert scalar(conn, "SELECT status FROM service_requests WHERE request_id = :r", r=req) == "IN_PROGRESS"

    tech = available_techs(conn, 1)[0]
    conn.cursor().callproc("sp_assign_technician", [wo, tech])
    schedule(conn, wo, FUTURE)
    conn.cursor().execute("UPDATE work_orders SET status = 'IN_PROGRESS' WHERE work_order_id = :w", w=wo)

    cur = conn.cursor()
    hist = cur.var(oracledb.NUMBER)
    cur.callproc("sp_complete_work_order", [wo, "Replaced the faulty part and tested.", 180, 2, 5, hist])

    assert scalar(conn, "SELECT status FROM work_orders WHERE work_order_id = :w", w=wo) == "COMPLETED"
    assert scalar(conn, "SELECT COUNT(*) FROM service_history WHERE work_order_id = :w", w=wo) == 1
    assert scalar(conn, "SELECT status FROM service_requests WHERE request_id = :r", r=req) == "RESOLVED"
    trail = [r[0] for r in conn.cursor().execute(
        "SELECT new_status FROM status_audit WHERE work_order_id = :w ORDER BY audit_id", w=wo)]
    assert trail == ["NEW", "ASSIGNED", "SCHEDULED", "IN_PROGRESS", "COMPLETED"]
    assert scalar(conn, "SELECT MIN(changed_by) FROM status_audit WHERE work_order_id = :w", w=wo) == "pytest"


def test_invalid_transition_is_rejected(conn):
    wo = create_wo(conn, new_request(conn))
    with pytest.raises(oracledb.DatabaseError) as e:
        conn.cursor().execute("UPDATE work_orders SET status = 'CANCELLED' WHERE work_order_id = :w", w=wo)
        conn.cursor().execute("UPDATE work_orders SET status = 'NEW' WHERE work_order_id = :w", w=wo)
    assert ora_code(e) == 20004


def test_cannot_complete_without_procedure(conn):
    wo = create_wo(conn, new_request(conn))
    conn.cursor().callproc("sp_assign_technician", [wo, available_techs(conn, 1)[0]])
    conn.cursor().execute("UPDATE work_orders SET status = 'IN_PROGRESS' WHERE work_order_id = :w", w=wo)
    with pytest.raises(oracledb.DatabaseError) as e:
        conn.cursor().execute("""UPDATE work_orders SET status = 'COMPLETED', actual_cost = 1,
                                 completed_at = SYSTIMESTAMP WHERE work_order_id = :w""", w=wo)
    assert ora_code(e) == 20010


def test_overlapping_appointment_rejected_but_back_to_back_allowed(conn):
    tech = available_techs(conn, 1)[0]
    wo1 = create_wo(conn, new_request(conn, "overlap 1"))
    wo2 = create_wo(conn, new_request(conn, "overlap 2"))
    for wo in (wo1, wo2):
        conn.cursor().callproc("sp_assign_technician", [wo, tech])
    schedule(conn, wo1, FUTURE)                                  # 09:00-11:00
    with pytest.raises(oracledb.DatabaseError) as e:
        schedule(conn, wo2, FUTURE + timedelta(hours=1))         # 10:00-12:00 overlaps
    assert ora_code(e) == 20005
    assert schedule(conn, wo2, FUTURE + timedelta(hours=2))      # 11:00-13:00 is fine


def test_failed_procedure_rolls_back_to_savepoint(conn):
    wo = create_wo(conn, new_request(conn))
    conn.cursor().callproc("sp_assign_technician", [wo, available_techs(conn, 1)[0]])
    conn.cursor().execute("UPDATE work_orders SET status = 'IN_PROGRESS' WHERE work_order_id = :w", w=wo)
    cur = conn.cursor()
    with pytest.raises(oracledb.DatabaseError) as e:
        cur.callproc("sp_complete_work_order", [wo, "short", 10, 1, None, cur.var(oracledb.NUMBER)])
    assert ora_code(e) == 20009
    assert scalar(conn, "SELECT status FROM work_orders WHERE work_order_id = :w", w=wo) == "IN_PROGRESS"
    assert scalar(conn, "SELECT COUNT(*) FROM service_history WHERE work_order_id = :w", w=wo) == 0


def test_cannot_assign_technician_on_leave(conn):
    on_leave = scalar(conn, "SELECT MIN(technician_id) FROM technicians WHERE availability = 'ON_LEAVE'")
    if on_leave is None:
        pytest.skip("no technician on leave in seed data")
    wo = create_wo(conn, new_request(conn))
    with pytest.raises(oracledb.DatabaseError) as e:
        conn.cursor().callproc("sp_assign_technician", [wo, on_leave])
    assert ora_code(e) == 20002


def test_explicit_cursor_report_produces_rows(conn):
    cur = conn.cursor()
    cur.callproc("dbms_output.enable", [None])
    cur.callproc("sp_technician_performance_report", [None, None])
    line, status, lines = cur.var(str), cur.var(int), []
    while True:
        cur.callproc("dbms_output.get_line", (line, status))
        if status.getvalue() != 0:
            break
        lines.append(line.getvalue() or "")
    assert lines[0] == "FIELDFLOW TECHNICIAN PERFORMANCE REPORT"
    assert any(l.startswith("TOTAL (") for l in lines)
    techs = scalar(conn, "SELECT COUNT(*) FROM technicians")
    assert f"TOTAL ({techs} technicians)" in "\n".join(lines)


def test_dashboard_view_matches_base_tables(conn):
    kpi = conn.cursor().execute("SELECT total_customers, completed_work_orders FROM v_dashboard_kpis").fetchone()
    assert kpi[0] == scalar(conn, "SELECT COUNT(*) FROM customers")
    assert kpi[1] == scalar(conn, "SELECT COUNT(*) FROM work_orders WHERE status = 'COMPLETED'")
