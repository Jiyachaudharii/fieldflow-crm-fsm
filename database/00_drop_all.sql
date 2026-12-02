-- =====================================================================
-- FieldFlow | 00_drop_all.sql
-- Removes ONLY FieldFlow objects so the scripts can be re-run cleanly.
-- Safe to run on a shared/school schema: nothing else is touched.
-- =====================================================================
SET SERVEROUTPUT ON
SET DEFINE OFF

DECLARE
  PROCEDURE drop_obj (p_type IN VARCHAR2, p_name IN VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE 'DROP ' || p_type || ' ' || p_name ||
      CASE WHEN p_type = 'TABLE' THEN ' CASCADE CONSTRAINTS PURGE' END;
    DBMS_OUTPUT.PUT_LINE('Dropped ' || LOWER(p_type) || ' ' || p_name);
  EXCEPTION
    WHEN OTHERS THEN
      -- -942 table/view missing, -4043 object missing, -4080 trigger missing
      IF SQLCODE NOT IN (-942, -4043, -4080) THEN
        RAISE;
      END IF;
  END drop_obj;
BEGIN
  -- Views
  drop_obj('VIEW', 'V_DASHBOARD_KPIS');
  drop_obj('VIEW', 'V_MONTHLY_REVENUE');
  drop_obj('VIEW', 'V_TECHNICIAN_WORKLOAD');
  drop_obj('VIEW', 'V_SERVICE_HISTORY_DETAILS');
  drop_obj('VIEW', 'V_WORK_ORDER_DETAILS');
  drop_obj('VIEW', 'V_CUSTOMER_SUMMARY');
  -- Procedures and functions
  drop_obj('PROCEDURE', 'SP_TECHNICIAN_PERFORMANCE_REPORT');
  drop_obj('PROCEDURE', 'SP_COMPLETE_WORK_ORDER');
  drop_obj('PROCEDURE', 'SP_CANCEL_APPOINTMENT');
  drop_obj('PROCEDURE', 'SP_SCHEDULE_APPOINTMENT');
  drop_obj('PROCEDURE', 'SP_ASSIGN_TECHNICIAN');
  drop_obj('PROCEDURE', 'SP_CREATE_WORK_ORDER');
  drop_obj('FUNCTION',  'FN_WO_TRANSITION_ALLOWED');
  -- Tables (CASCADE CONSTRAINTS also drops their triggers and indexes)
  drop_obj('TABLE', 'STATUS_AUDIT');
  drop_obj('TABLE', 'SERVICE_HISTORY');
  drop_obj('TABLE', 'APPOINTMENTS');
  drop_obj('TABLE', 'WORK_ORDERS');
  drop_obj('TABLE', 'SERVICE_REQUESTS');
  drop_obj('TABLE', 'TECHNICIANS');
  drop_obj('TABLE', 'INTERACTIONS');
  drop_obj('TABLE', 'LEADS');
  drop_obj('TABLE', 'CUSTOMERS');
  drop_obj('TABLE', 'USERS');
END;
/
