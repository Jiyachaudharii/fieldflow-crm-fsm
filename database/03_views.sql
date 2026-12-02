-- =====================================================================
-- FieldFlow | 03_views.sql
-- Reusable views built on joins and aggregates. The Flask app reads
-- these directly, so the business logic for "what a work order looks
-- like" or "how revenue is counted" lives in ONE place: the database.
-- =====================================================================
SET DEFINE OFF

-- Work orders with their request, customer and technician (INNER + LEFT JOIN)
CREATE OR REPLACE VIEW v_work_order_details AS
SELECT wo.work_order_id,
       'WO-' || LPAD(wo.work_order_id, 5, '0')            AS wo_number,
       wo.status,
       wo.estimated_cost,
       wo.actual_cost,
       wo.labor_hours,
       wo.created_at,
       wo.assigned_at,
       wo.completed_at,
       wo.updated_at,
       sr.request_id,
       sr.title,
       sr.description,
       sr.priority,
       sr.status                                          AS request_status,
       c.customer_id,
       c.customer_name,
       c.contact_name,
       c.phone                                            AS customer_phone,
       c.address_line || ', ' || c.city || ', ' || c.state_code || ' ' || c.postal_code AS service_address,
       t.technician_id,
       tu.user_id                                         AS technician_user_id,
       tu.full_name                                       AS technician_name,
       t.specialization,
       (SELECT MIN(a.scheduled_start)
          FROM appointments a
         WHERE a.work_order_id = wo.work_order_id
           AND a.status = 'SCHEDULED')                    AS next_visit
  FROM work_orders wo
  JOIN service_requests sr ON sr.request_id  = wo.request_id
  JOIN customers c         ON c.customer_id  = sr.customer_id
  LEFT JOIN technicians t  ON t.technician_id = wo.technician_id
  LEFT JOIN users tu       ON tu.user_id      = t.user_id;

-- Completed work, linked to customer, work order and technician
CREATE OR REPLACE VIEW v_service_history_details AS
SELECT sh.history_id,
       sh.work_order_id,
       'WO-' || LPAD(sh.work_order_id, 5, '0')            AS wo_number,
       sh.work_summary,
       sh.labor_hours,
       sh.final_cost,
       sh.customer_rating,
       sh.completed_at,
       sr.request_id,
       sr.title,
       sr.priority,
       c.customer_id,
       c.customer_name,
       t.technician_id,
       u.full_name                                        AS technician_name,
       ROUND((CAST(sh.completed_at AS DATE) - CAST(sr.created_at AS DATE)) * 24, 1) AS hours_to_resolve
  FROM service_history sh
  JOIN work_orders wo      ON wo.work_order_id = sh.work_order_id
  JOIN service_requests sr ON sr.request_id    = wo.request_id
  JOIN customers c         ON c.customer_id    = sr.customer_id
  JOIN technicians t       ON t.technician_id  = sh.technician_id
  JOIN users u             ON u.user_id        = t.user_id;

-- Workload per technician (LEFT JOIN keeps technicians with zero jobs)
CREATE OR REPLACE VIEW v_technician_workload AS
SELECT t.technician_id,
       u.user_id,
       u.full_name,
       u.email,
       u.is_active,
       t.specialization,
       t.skill_level,
       t.hourly_rate,
       t.phone,
       t.availability,
       COUNT(wo.work_order_id)                                                   AS total_jobs,
       COUNT(CASE WHEN wo.status = 'COMPLETED' THEN 1 END)                       AS completed_jobs,
       COUNT(CASE WHEN wo.status IN ('ASSIGNED', 'SCHEDULED', 'IN_PROGRESS', 'ON_HOLD') THEN 1 END) AS open_jobs,
       NVL(SUM(CASE WHEN wo.status = 'COMPLETED' THEN wo.actual_cost END), 0)    AS revenue,
       ROUND(100 * COUNT(CASE WHEN wo.status = 'COMPLETED' THEN 1 END)
             / NULLIF(COUNT(CASE WHEN wo.status <> 'CANCELLED' THEN 1 END), 0), 1) AS completion_rate
  FROM technicians t
  JOIN users u            ON u.user_id = t.user_id
  LEFT JOIN work_orders wo ON wo.technician_id = t.technician_id
 GROUP BY t.technician_id, u.user_id, u.full_name, u.email, u.is_active,
          t.specialization, t.skill_level, t.hourly_rate, t.phone, t.availability;

-- Revenue by calendar month (aggregate + GROUP BY)
CREATE OR REPLACE VIEW v_monthly_revenue AS
SELECT TRUNC(CAST(completed_at AS DATE), 'MM') AS month_start,
       COUNT(*)                                AS jobs_completed,
       SUM(final_cost)                         AS revenue,
       ROUND(AVG(final_cost), 2)               AS avg_ticket
  FROM service_history
 GROUP BY TRUNC(CAST(completed_at AS DATE), 'MM');

-- One customer per row with their service footprint
CREATE OR REPLACE VIEW v_customer_summary AS
SELECT c.customer_id,
       c.customer_name,
       c.customer_type,
       c.contact_name,
       c.email,
       c.phone,
       c.city,
       c.state_code,
       c.created_at,
       COUNT(DISTINCT sr.request_id)                                        AS total_requests,
       COUNT(DISTINCT CASE WHEN sr.status IN ('OPEN', 'IN_PROGRESS') THEN sr.request_id END) AS open_requests,
       NVL(SUM(sh.final_cost), 0)                                           AS lifetime_value,
       MAX(sh.completed_at)                                                 AS last_service_at
  FROM customers c
  LEFT JOIN service_requests sr ON sr.customer_id  = c.customer_id
  LEFT JOIN work_orders wo      ON wo.request_id   = sr.request_id
  LEFT JOIN service_history sh  ON sh.work_order_id = wo.work_order_id
 GROUP BY c.customer_id, c.customer_name, c.customer_type, c.contact_name,
          c.email, c.phone, c.city, c.state_code, c.created_at;

-- Single-row KPI view that powers the dashboard cards (scalar subqueries)
CREATE OR REPLACE VIEW v_dashboard_kpis AS
SELECT (SELECT COUNT(*) FROM customers)                                                      AS total_customers,
       (SELECT COUNT(*) FROM service_requests WHERE status IN ('OPEN', 'IN_PROGRESS'))         AS open_requests,
       (SELECT COUNT(*) FROM work_orders)                                                    AS total_work_orders,
       (SELECT COUNT(*) FROM work_orders WHERE status = 'COMPLETED')                         AS completed_work_orders,
       (SELECT COUNT(*) FROM work_orders
         WHERE status IN ('NEW', 'ASSIGNED', 'SCHEDULED', 'IN_PROGRESS', 'ON_HOLD'))         AS pending_work_orders,
       (SELECT COUNT(*) FROM technicians t JOIN users u ON u.user_id = t.user_id
         WHERE t.availability = 'AVAILABLE' AND u.is_active = 'Y')                           AS available_technicians,
       (SELECT COUNT(*) FROM technicians t JOIN users u ON u.user_id = t.user_id
         WHERE u.is_active = 'Y')                                                            AS active_technicians,
       (SELECT NVL(SUM(final_cost), 0) FROM service_history
         WHERE completed_at >= TRUNC(SYSDATE, 'MM'))                                         AS revenue_this_month,
       (SELECT NVL(SUM(final_cost), 0) FROM service_history
         WHERE completed_at >= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -1)
           AND completed_at <  TRUNC(SYSDATE, 'MM'))                                         AS revenue_last_month,
       (SELECT ROUND(100 * COUNT(CASE WHEN status = 'COMPLETED' THEN 1 END)
                     / NULLIF(COUNT(CASE WHEN status <> 'CANCELLED' THEN 1 END), 0), 1)
          FROM work_orders)                                                                  AS completion_rate,
       (SELECT COUNT(*) FROM appointments
         WHERE status = 'SCHEDULED' AND scheduled_start >= SYSTIMESTAMP)                     AS upcoming_appointments,
       (SELECT ROUND(AVG(customer_rating), 2) FROM service_history)                          AS avg_rating
  FROM dual;
