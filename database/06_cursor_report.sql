-- =====================================================================
-- FieldFlow | 06_cursor_report.sql
-- REQUIRED EXPLICIT CURSOR: technician performance report.
--
-- Uses a parameterised explicit cursor with OPEN / FETCH / CLOSE and
-- the %NOTFOUND, %ROWCOUNT and %ISOPEN attributes. Output goes to
-- DBMS_OUTPUT so it can be run in SQL Developer; the Flask "Reports"
-- page calls the same procedure and reads DBMS_OUTPUT back.
--
-- Run it:   SET SERVEROUTPUT ON
--           EXEC sp_technician_performance_report;
--           EXEC sp_technician_performance_report(DATE '2026-09-01', SYSDATE);
-- =====================================================================
SET DEFINE OFF

CREATE OR REPLACE PROCEDURE sp_technician_performance_report (
  p_from_date IN DATE DEFAULT NULL,
  p_to_date   IN DATE DEFAULT NULL
) IS
  CURSOR c_tech_performance (cp_from DATE, cp_to DATE) IS
    SELECT u.full_name,
           t.specialization,
           COUNT(wo.work_order_id)                                          AS total_jobs,
           COUNT(CASE WHEN wo.status = 'COMPLETED' THEN 1 END)              AS completed_jobs,
           COUNT(CASE WHEN wo.status IN ('NEW', 'ASSIGNED', 'SCHEDULED',
                                         'IN_PROGRESS', 'ON_HOLD') THEN 1 END) AS pending_jobs,
           NVL(SUM(CASE WHEN wo.status = 'COMPLETED' THEN wo.actual_cost END), 0) AS revenue
      FROM technicians t
      JOIN users u ON u.user_id = t.user_id
      LEFT JOIN work_orders wo
             ON wo.technician_id = t.technician_id
            AND wo.status <> 'CANCELLED'
            AND (cp_from IS NULL OR wo.created_at >= cp_from)
            AND (cp_to   IS NULL OR wo.created_at <  cp_to + 1)
     GROUP BY u.full_name, t.specialization
     ORDER BY completed_jobs DESC, u.full_name;

  r_tech            c_tech_performance%ROWTYPE;
  l_pct             NUMBER(5,1);
  l_total_jobs      PLS_INTEGER := 0;
  l_total_completed PLS_INTEGER := 0;
  l_total_pending   PLS_INTEGER := 0;
  l_total_revenue   NUMBER      := 0;
  l_rows            PLS_INTEGER := 0;
  l_line            VARCHAR2(200) := RPAD('-', 98, '-');
BEGIN
  DBMS_OUTPUT.PUT_LINE('FIELDFLOW TECHNICIAN PERFORMANCE REPORT');
  DBMS_OUTPUT.PUT_LINE('Period: ' || NVL(TO_CHAR(p_from_date, 'YYYY-MM-DD'), 'all time') ||
                       ' to ' || NVL(TO_CHAR(p_to_date, 'YYYY-MM-DD'), 'today') ||
                       '   |   Generated: ' || TO_CHAR(SYSDATE, 'YYYY-MM-DD HH24:MI'));
  DBMS_OUTPUT.PUT_LINE(l_line);
  DBMS_OUTPUT.PUT_LINE(RPAD('Technician', 18) || RPAD('Specialization', 36) ||
                       LPAD('Total', 7) || LPAD('Done', 7) || LPAD('Pending', 9) ||
                       LPAD('Complete', 10) || LPAD('Revenue', 11));
  DBMS_OUTPUT.PUT_LINE(l_line);

  OPEN c_tech_performance(p_from_date, p_to_date);
  LOOP
    FETCH c_tech_performance INTO r_tech;
    EXIT WHEN c_tech_performance%NOTFOUND;

    l_pct := CASE WHEN r_tech.total_jobs = 0 THEN 0
                  ELSE ROUND(100 * r_tech.completed_jobs / r_tech.total_jobs, 1) END;

    DBMS_OUTPUT.PUT_LINE(
      RPAD(SUBSTR(r_tech.full_name, 1, 17), 18) ||
      RPAD(SUBSTR(r_tech.specialization, 1, 35), 36) ||
      LPAD(r_tech.total_jobs, 7) ||
      LPAD(r_tech.completed_jobs, 7) ||
      LPAD(r_tech.pending_jobs, 9) ||
      LPAD(TO_CHAR(l_pct, 'FM990.0') || '%', 10) ||
      LPAD(TO_CHAR(r_tech.revenue, 'FM$999,990'), 11));

    l_total_jobs      := l_total_jobs + r_tech.total_jobs;
    l_total_completed := l_total_completed + r_tech.completed_jobs;
    l_total_pending   := l_total_pending + r_tech.pending_jobs;
    l_total_revenue   := l_total_revenue + r_tech.revenue;
  END LOOP;
  l_rows := c_tech_performance%ROWCOUNT;
  CLOSE c_tech_performance;

  DBMS_OUTPUT.PUT_LINE(l_line);
  DBMS_OUTPUT.PUT_LINE(
    RPAD('TOTAL (' || l_rows || ' technicians)', 54) ||
    LPAD(l_total_jobs, 7) || LPAD(l_total_completed, 7) || LPAD(l_total_pending, 9) ||
    LPAD(CASE WHEN l_total_jobs = 0 THEN '0.0'
              ELSE TO_CHAR(ROUND(100 * l_total_completed / l_total_jobs, 1), 'FM990.0') END || '%', 10) ||
    LPAD(TO_CHAR(l_total_revenue, 'FM$999,990'), 11));

EXCEPTION
  WHEN OTHERS THEN
    IF c_tech_performance%ISOPEN THEN
      CLOSE c_tech_performance;
    END IF;
    RAISE;
END sp_technician_performance_report;
/
