-- =====================================================================
-- FieldFlow | 08_test_queries.sql
-- Showcase queries for the report/presentation: joins, aggregates,
-- GROUP BY / HAVING, subqueries, views, DML and the PL/SQL objects.
-- Read-only except section 6, which is rolled back.
-- =====================================================================
SET DEFINE OFF
SET SERVEROUTPUT ON
SET LINESIZE 200
SET PAGESIZE 100

-- 1. INNER JOIN: full service history for one customer
SELECT c.customer_name,
       'WO-' || LPAD(wo.work_order_id, 5, '0') AS wo_number,
       sr.title,
       u.full_name                              AS technician,
       TO_CHAR(sh.completed_at, 'YYYY-MM-DD')   AS completed,
       sh.final_cost
  FROM customers c
  JOIN service_requests sr ON sr.customer_id   = c.customer_id
  JOIN work_orders wo      ON wo.request_id    = sr.request_id
  JOIN service_history sh  ON sh.work_order_id = wo.work_order_id
  JOIN technicians t       ON t.technician_id  = sh.technician_id
  JOIN users u             ON u.user_id        = t.user_id
 WHERE c.customer_name = 'Riverside Dental Group'
 ORDER BY sh.completed_at DESC;

-- 2. LEFT JOIN: every customer, including those with no requests yet
SELECT c.customer_name, COUNT(sr.request_id) AS requests
  FROM customers c
  LEFT JOIN service_requests sr ON sr.customer_id = c.customer_id
 GROUP BY c.customer_name
 ORDER BY requests, c.customer_name;

-- 3. GROUP BY + HAVING: repeat customers worth more than $500
SELECT c.customer_name,
       COUNT(sh.history_id)  AS jobs_completed,
       SUM(sh.final_cost)    AS total_billed
  FROM customers c
  JOIN service_requests sr ON sr.customer_id   = c.customer_id
  JOIN work_orders wo      ON wo.request_id    = sr.request_id
  JOIN service_history sh  ON sh.work_order_id = wo.work_order_id
 GROUP BY c.customer_name
HAVING COUNT(sh.history_id) >= 2 AND SUM(sh.final_cost) > 500
 ORDER BY total_billed DESC;

-- 4. Aggregates: average resolution time and cost by priority
SELECT sr.priority,
       COUNT(*)                                                                      AS jobs,
       ROUND(AVG((CAST(sh.completed_at AS DATE) - CAST(sr.created_at AS DATE)) * 24), 1) AS avg_hours_to_resolve,
       ROUND(AVG(sh.final_cost), 2)                                                  AS avg_cost,
       MAX(sh.final_cost)                                                            AS max_cost
  FROM service_requests sr
  JOIN work_orders wo     ON wo.request_id    = sr.request_id
  JOIN service_history sh ON sh.work_order_id = wo.work_order_id
 GROUP BY sr.priority
 ORDER BY DECODE(sr.priority, 'CRITICAL', 1, 'HIGH', 2, 'MEDIUM', 3, 4);

-- 5a. Subquery: technicians who billed more than the team average
SELECT full_name, revenue
  FROM v_technician_workload
 WHERE revenue > (SELECT AVG(revenue) FROM v_technician_workload)
 ORDER BY revenue DESC;

-- 5b. Correlated subquery: open requests with no work order yet
SELECT sr.request_id, sr.title, sr.priority, sr.created_at
  FROM service_requests sr
 WHERE sr.status = 'OPEN'
   AND NOT EXISTS (SELECT 1 FROM work_orders wo
                    WHERE wo.request_id = sr.request_id
                      AND wo.status <> 'CANCELLED')
 ORDER BY DECODE(sr.priority, 'CRITICAL', 1, 'HIGH', 2, 'MEDIUM', 3, 4), sr.created_at;

-- Views
SELECT * FROM v_dashboard_kpis;
SELECT TO_CHAR(month_start, 'YYYY-MM') AS month, jobs_completed, revenue, avg_ticket
  FROM v_monthly_revenue ORDER BY month_start;
SELECT full_name, total_jobs, completed_jobs, open_jobs, completion_rate, revenue
  FROM v_technician_workload ORDER BY completed_jobs DESC;

-- Audit trail written by trg_wo_status_audit for one work order
SELECT audit_id, old_status, new_status, changed_by, TO_CHAR(changed_at, 'YYYY-MM-DD HH24:MI') AS changed_at
  FROM status_audit
 WHERE work_order_id = (SELECT MIN(work_order_id) FROM work_orders)
 ORDER BY audit_id;

-- Explicit-cursor report
EXEC sp_technician_performance_report;

-- 6. DML demo (UPDATE + DELETE), rolled back so data is unchanged
UPDATE customers SET notes = 'Prefers text message reminders.' WHERE customer_name = 'Maple Street Bakery';
DELETE FROM interactions WHERE interaction_type = 'NOTE' AND ROWNUM = 1;
ROLLBACK;
