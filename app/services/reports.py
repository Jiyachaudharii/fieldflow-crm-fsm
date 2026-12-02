"""Dashboard and report queries. Every number shown in the UI comes from here."""
from ..db import call_with_dbms_output, query_all, query_one


def kpis() -> dict:
    return query_one("SELECT * FROM v_dashboard_kpis")


def monthly_revenue(months: int = 6) -> list[dict]:
    """Last N months including months with zero revenue (CONNECT BY row generator + LEFT JOIN)."""
    return query_all(
        """SELECT TO_CHAR(m.month_start, 'Mon YYYY') AS label,
                  NVL(r.revenue, 0)        AS revenue,
                  NVL(r.jobs_completed, 0) AS jobs
             FROM (SELECT ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -(LEVEL - 1)) AS month_start
                     FROM dual CONNECT BY LEVEL <= :n) m
             LEFT JOIN v_monthly_revenue r ON r.month_start = m.month_start
            ORDER BY m.month_start""",
        {"n": months},
    )


def work_order_status_breakdown() -> list[dict]:
    return query_all(
        """SELECT status, COUNT(*) AS cnt FROM work_orders GROUP BY status
            ORDER BY DECODE(status, 'NEW', 1, 'ASSIGNED', 2, 'SCHEDULED', 3, 'IN_PROGRESS', 4,
                                    'ON_HOLD', 5, 'COMPLETED', 6, 7)"""
    )


def technician_workload() -> list[dict]:
    return query_all(
        "SELECT * FROM v_technician_workload WHERE is_active = 'Y' ORDER BY open_jobs DESC, full_name"
    )


def recent_activity(limit: int = 8, technician_id=None) -> list[dict]:
    sql = """SELECT sa.*, d.wo_number, d.title, d.customer_name,
                    NVL(u.full_name, sa.changed_by) AS changed_by_name
               FROM status_audit sa
               JOIN v_work_order_details d ON d.work_order_id = sa.work_order_id
               LEFT JOIN users u ON u.email = sa.changed_by"""
    params = {"n": limit}
    if technician_id:
        sql += " WHERE d.technician_id = :tech"
        params["tech"] = technician_id
    sql += " ORDER BY sa.changed_at DESC, sa.audit_id DESC FETCH FIRST :n ROWS ONLY"
    return query_all(sql, params)


def upcoming_appointments(limit: int = 6, technician_id=None) -> list[dict]:
    sql = """SELECT a.appointment_id, a.scheduled_start, a.scheduled_end, d.work_order_id, d.wo_number,
                    d.title, d.customer_name, d.service_address, d.technician_name, d.priority
               FROM appointments a
               JOIN v_work_order_details d ON d.work_order_id = a.work_order_id
              WHERE a.status = 'SCHEDULED' AND a.scheduled_end >= SYSTIMESTAMP"""
    params = {"n": limit}
    if technician_id:
        sql += " AND a.technician_id = :tech"
        params["tech"] = technician_id
    sql += " ORDER BY a.scheduled_start FETCH FIRST :n ROWS ONLY"
    return query_all(sql, params)


def needs_attention(limit: int = 6) -> list[dict]:
    """Open requests with no active work order, most urgent first (correlated NOT EXISTS)."""
    return query_all(
        """SELECT sr.request_id, sr.title, sr.priority, sr.created_at, c.customer_name
             FROM service_requests sr
             JOIN customers c ON c.customer_id = sr.customer_id
            WHERE sr.status = 'OPEN'
              AND NOT EXISTS (SELECT 1 FROM work_orders wo
                               WHERE wo.request_id = sr.request_id AND wo.status <> 'CANCELLED')
            ORDER BY DECODE(sr.priority, 'CRITICAL', 1, 'HIGH', 2, 'MEDIUM', 3, 4), sr.created_at
            FETCH FIRST :n ROWS ONLY""",
        {"n": limit},
    )


def technician_summary(technician_id: int) -> dict:
    return query_one(
        """SELECT w.*,
                  (SELECT ROUND(AVG(customer_rating), 2) FROM service_history sh
                    WHERE sh.technician_id = w.technician_id) AS avg_rating,
                  (SELECT COUNT(*) FROM service_history sh
                    WHERE sh.technician_id = w.technician_id
                      AND sh.completed_at >= TRUNC(SYSDATE, 'MM')) AS completed_this_month,
                  (SELECT COUNT(*) FROM appointments a
                    WHERE a.technician_id = w.technician_id AND a.status = 'SCHEDULED'
                      AND a.scheduled_start < TRUNC(SYSDATE) + 1
                      AND a.scheduled_end >= SYSTIMESTAMP) AS visits_today
             FROM v_technician_workload w
            WHERE w.technician_id = :id""",
        {"id": technician_id},
    )


# ------------------------------------------------------------- reports page
def technician_cursor_report(date_from=None, date_to=None) -> list[str]:
    """Runs the explicit-cursor PL/SQL procedure and returns its DBMS_OUTPUT lines."""
    return call_with_dbms_output("sp_technician_performance_report", [date_from, date_to])


def top_customers(min_jobs: int = 2) -> list[dict]:
    return query_all(
        """SELECT c.customer_id, c.customer_name,
                  COUNT(sh.history_id)          AS jobs_completed,
                  SUM(sh.final_cost)            AS total_billed,
                  ROUND(AVG(sh.customer_rating), 1) AS avg_rating
             FROM customers c
             JOIN service_requests sr ON sr.customer_id   = c.customer_id
             JOIN work_orders wo      ON wo.request_id    = sr.request_id
             JOIN service_history sh  ON sh.work_order_id = wo.work_order_id
            GROUP BY c.customer_id, c.customer_name
           HAVING COUNT(sh.history_id) >= :min_jobs
            ORDER BY total_billed DESC
            FETCH FIRST 10 ROWS ONLY""",
        {"min_jobs": min_jobs},
    )


def priority_stats() -> list[dict]:
    return query_all(
        """SELECT sr.priority,
                  COUNT(*) AS jobs,
                  ROUND(AVG((CAST(sh.completed_at AS DATE) - CAST(sr.created_at AS DATE)) * 24), 1) AS avg_hours,
                  ROUND(AVG(sh.final_cost), 2) AS avg_cost
             FROM service_requests sr
             JOIN work_orders wo     ON wo.request_id    = sr.request_id
             JOIN service_history sh ON sh.work_order_id = wo.work_order_id
            GROUP BY sr.priority
            ORDER BY DECODE(sr.priority, 'CRITICAL', 1, 'HIGH', 2, 'MEDIUM', 3, 4)"""
    )


def lead_funnel() -> list[dict]:
    return query_all(
        """SELECT source,
                  COUNT(*) AS leads,
                  COUNT(CASE WHEN status = 'CONVERTED' THEN 1 END) AS converted,
                  ROUND(100 * COUNT(CASE WHEN status = 'CONVERTED' THEN 1 END) / COUNT(*), 0) AS conversion_rate,
                  SUM(estimated_value) AS pipeline_value
             FROM leads GROUP BY source ORDER BY leads DESC, source"""
    )
