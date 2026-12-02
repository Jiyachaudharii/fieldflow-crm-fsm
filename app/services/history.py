from ..db import paginate, query_one


def list_history(technician_id=None, q=None, date_from=None, date_to=None, page=1):
    where = " WHERE 1 = 1"
    params = {}
    if technician_id:
        where += " AND technician_id = :tech"
        params["tech"] = technician_id
    if q:
        where += " AND (UPPER(customer_name) LIKE :q OR UPPER(title) LIKE :q OR UPPER(work_summary) LIKE :q)"
        params["q"] = f"%{q.strip().upper()}%"
    if date_from:
        where += " AND completed_at >= :d_from"
        params["d_from"] = date_from
    if date_to:
        where += " AND completed_at < :d_to + 1"
        params["d_to"] = date_to
    totals = query_one(
        f"""SELECT COUNT(*) AS jobs, NVL(SUM(final_cost), 0) AS revenue,
                   ROUND(AVG(customer_rating), 2) AS avg_rating, ROUND(SUM(labor_hours), 1) AS hours
              FROM v_service_history_details{where}""",
        params,
    )
    page_obj = paginate(f"SELECT * FROM v_service_history_details{where} ORDER BY completed_at DESC", params, page)
    return page_obj, totals
