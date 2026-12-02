-- =====================================================================
-- FieldFlow | 09_db_tests.sql
-- Automated database tests. Each test prints PASS/FAIL; the whole run
-- is rolled back at the end so demo data is left unchanged.
-- Covers: CHECK, UNIQUE, FK constraints, every trigger, every
-- procedure, valid + invalid paths, and savepoint rollback.
-- =====================================================================
SET DEFINE OFF
SET SERVEROUTPUT ON SIZE UNLIMITED

DECLARE
  l_pass  PLS_INTEGER := 0;
  l_fail  PLS_INTEGER := 0;
  l_cust  NUMBER;
  l_req   NUMBER;
  l_wo    NUMBER;
  l_tech  NUMBER;
  l_tech2 NUMBER;
  l_appt  NUMBER;
  l_appt2 NUMBER;
  l_hist  NUMBER;
  l_n     NUMBER;
  l_s     VARCHAR2(30);
  l_base  DATE := TRUNC(SYSDATE) + 30;   -- far enough ahead to avoid demo appointments

  PROCEDURE check_that (p_name IN VARCHAR2, p_ok IN BOOLEAN) IS
  BEGIN
    IF p_ok THEN
      l_pass := l_pass + 1;
      DBMS_OUTPUT.PUT_LINE('PASS  ' || p_name);
    ELSE
      l_fail := l_fail + 1;
      DBMS_OUTPUT.PUT_LINE('FAIL  ' || p_name);
    END IF;
  END check_that;

  -- Runs a PL/SQL block and expects it to raise p_code
  PROCEDURE expect_error (p_name IN VARCHAR2, p_code IN NUMBER, p_block IN VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE 'BEGIN ' || p_block || ' END;';
    check_that(p_name || ' (no error raised)', FALSE);
  EXCEPTION
    WHEN OTHERS THEN
      check_that(p_name || ' [ORA' || SQLCODE || ']', SQLCODE = p_code);
  END expect_error;
BEGIN
  SAVEPOINT db_tests;
  DBMS_SESSION.SET_IDENTIFIER('db-test-suite');

  SELECT MIN(customer_id) INTO l_cust FROM customers;
  SELECT MIN(t.technician_id) INTO l_tech
    FROM technicians t JOIN users u ON u.user_id = t.user_id
   WHERE t.availability = 'AVAILABLE' AND u.is_active = 'Y';
  SELECT MAX(t.technician_id) INTO l_tech2
    FROM technicians t JOIN users u ON u.user_id = t.user_id
   WHERE t.availability = 'AVAILABLE' AND u.is_active = 'Y' AND t.technician_id <> l_tech;

  DBMS_OUTPUT.PUT_LINE('--- Constraints');
  expect_error('CHECK rejects invalid priority', -2290,
    'INSERT INTO service_requests (customer_id, title, description, priority) VALUES (' || l_cust || ', ''t'', ''d'', ''URGENT'');');
  expect_error('FK rejects unknown customer', -2291,
    'INSERT INTO service_requests (customer_id, title, description) VALUES (-1, ''t'', ''d'');');
  expect_error('UNIQUE rejects duplicate user email', -1,
    'INSERT INTO users (full_name, email, password_hash, user_role) VALUES (''Dup'', ''admin@fieldflow.demo'', ''x'', ''ADMIN'');');
  expect_error('NOT NULL rejects missing phone', -1400,
    'INSERT INTO customers (customer_name, phone, address_line, city, state_code, postal_code) VALUES (''X'', NULL, ''a'', ''b'', ''NJ'', ''07601'');');
  expect_error('CHECK rejects converted lead without customer', -2290,
    'INSERT INTO leads (contact_name, email, source, status) VALUES (''X'', ''x@x.example'', ''WEBSITE'', ''CONVERTED'');');
  expect_error('FK prevents deleting a customer with requests', -2292,
    'DELETE FROM customers WHERE customer_id = (SELECT MIN(customer_id) FROM service_requests);');

  DBMS_OUTPUT.PUT_LINE('--- Work-order lifecycle');
  INSERT INTO service_requests (customer_id, title, description, priority)
  VALUES (l_cust, 'DB test request', 'Created by 09_db_tests.sql', 'HIGH')
  RETURNING request_id INTO l_req;

  sp_create_work_order(l_req, 150, NULL, l_wo);
  SELECT status INTO l_s FROM service_requests WHERE request_id = l_req;
  check_that('sp_create_work_order creates WO; trigger sets request IN_PROGRESS', l_wo IS NOT NULL AND l_s = 'IN_PROGRESS');

  SELECT COUNT(*) INTO l_n FROM status_audit WHERE work_order_id = l_wo AND old_status IS NULL AND new_status = 'NEW';
  check_that('Audit trigger logs creation (NULL -> NEW)', l_n = 1);

  expect_error('Unique index blocks a 2nd active WO for one request', -20008,
    'DECLARE x NUMBER; BEGIN sp_create_work_order(' || l_req || ', 10, NULL, x); END;');

  expect_error('Invalid transition NEW -> IN_PROGRESS rejected', -20004,
    'UPDATE work_orders SET status = ''IN_PROGRESS'', technician_id = ' || l_tech || ' WHERE work_order_id = ' || l_wo || ';');

  expect_error('Direct INSERT with non-NEW status rejected', -20004,
    'INSERT INTO work_orders (request_id, status, technician_id) VALUES (' || l_req || ', ''ASSIGNED'', ' || l_tech || ');');

  expect_error('Scheduling before assignment rejected', -20006,
    'DECLARE x NUMBER; BEGIN sp_schedule_appointment(' || l_wo || ', SYSDATE + 30, SYSDATE + 30.1, NULL, NULL, x); END;');

  sp_assign_technician(l_wo, l_tech);
  SELECT status, technician_id INTO l_s, l_n FROM work_orders WHERE work_order_id = l_wo;
  check_that('sp_assign_technician sets ASSIGNED + technician', l_s = 'ASSIGNED' AND l_n = l_tech);

  expect_error('Assigning an unknown technician rejected', -20002,
    'sp_assign_technician(' || l_wo || ', -1);');

  sp_schedule_appointment(l_wo, l_base + 9 / 24, l_base + 11 / 24, 'test', NULL, l_appt);
  SELECT status INTO l_s FROM work_orders WHERE work_order_id = l_wo;
  check_that('sp_schedule_appointment books visit and sets SCHEDULED', l_appt IS NOT NULL AND l_s = 'SCHEDULED');

  expect_error('Overlapping appointment for same technician rejected', -20005,
    'DECLARE x NUMBER; BEGIN sp_schedule_appointment(' || l_wo || ', TRUNC(SYSDATE) + 30 + 10/24, TRUNC(SYSDATE) + 30 + 12/24, NULL, NULL, x); END;');

  expect_error('End time before start rejected', -20006,
    'DECLARE x NUMBER; BEGIN sp_schedule_appointment(' || l_wo || ', SYSDATE + 31, SYSDATE + 30.9, NULL, NULL, x); END;');

  sp_schedule_appointment(l_wo, l_base + 11 / 24, l_base + 12 / 24, 'back-to-back', NULL, l_appt2);
  check_that('Back-to-back (touching) appointment allowed', l_appt2 IS NOT NULL);

  expect_error('Moving an appointment onto another one rejected (UPDATE path)', -20005,
    'UPDATE appointments SET scheduled_start = TRUNC(SYSDATE) + 30 + 9.5/24 WHERE appointment_id = ' || l_appt2 || ';');

  expect_error('Completing a SCHEDULED work order rejected', -20007,
    'DECLARE x NUMBER; BEGIN sp_complete_work_order(' || l_wo || ', ''Fixed it properly'', 100, 1, 5, x); END;');

  UPDATE work_orders SET status = 'IN_PROGRESS' WHERE work_order_id = l_wo;

  expect_error('Direct UPDATE to COMPLETED (bypassing procedure) rejected', -20010,
    'UPDATE work_orders SET status = ''COMPLETED'', actual_cost = 1, completed_at = SYSTIMESTAMP WHERE work_order_id = ' || l_wo || ';');

  expect_error('Completion with too-short summary rejected', -20009,
    'DECLARE x NUMBER; BEGIN sp_complete_work_order(' || l_wo || ', ''done'', 100, 1, 5, x); END;');

  SELECT status INTO l_s FROM work_orders WHERE work_order_id = l_wo;
  SELECT COUNT(*) INTO l_n FROM service_history WHERE work_order_id = l_wo;
  check_that('Failed completion rolled back to savepoint (still IN_PROGRESS, no history)', l_s = 'IN_PROGRESS' AND l_n = 0);

  sp_complete_work_order(l_wo, 'Replaced the faulty component and tested.', 175.50, 2, 5, l_hist);
  SELECT COUNT(*) INTO l_n FROM service_history WHERE history_id = l_hist AND final_cost = 175.50;
  check_that('sp_complete_work_order writes SERVICE_HISTORY', l_n = 1);

  SELECT status INTO l_s FROM work_orders WHERE work_order_id = l_wo;
  check_that('Work order is COMPLETED', l_s = 'COMPLETED');

  SELECT status INTO l_s FROM service_requests WHERE request_id = l_req;
  check_that('Sync trigger marks request RESOLVED', l_s = 'RESOLVED');

  SELECT COUNT(*) INTO l_n FROM appointments WHERE work_order_id = l_wo AND status = 'COMPLETED';
  check_that('Open visits marked COMPLETED', l_n = 2);

  SELECT COUNT(*) INTO l_n FROM status_audit WHERE work_order_id = l_wo;
  check_that('Audit trail has 5 rows (NEW, ASSIGNED, SCHEDULED, IN_PROGRESS, COMPLETED)', l_n = 5);

  SELECT COUNT(*) INTO l_n FROM status_audit WHERE work_order_id = l_wo AND changed_by = 'db-test-suite';
  check_that('Audit captures client identifier as changed_by', l_n = 5);

  expect_error('COMPLETED is final (COMPLETED -> IN_PROGRESS rejected)', -20004,
    'UPDATE work_orders SET status = ''IN_PROGRESS'', completed_at = NULL WHERE work_order_id = ' || l_wo || ';');

  DBMS_OUTPUT.PUT_LINE('--- Reassignment and cancellation');
  INSERT INTO service_requests (customer_id, title, description)
  VALUES (l_cust, 'DB test request 2', 'Reassignment test')
  RETURNING request_id INTO l_req;
  sp_create_work_order(l_req, 0, NULL, l_wo);
  sp_assign_technician(l_wo, l_tech);
  sp_schedule_appointment(l_wo, l_base + 14 / 24, l_base + 15 / 24, NULL, NULL, l_appt);
  sp_assign_technician(l_wo, l_tech2);
  SELECT status INTO l_s FROM appointments WHERE appointment_id = l_appt;
  SELECT COUNT(*) INTO l_n FROM work_orders WHERE work_order_id = l_wo AND status = 'ASSIGNED' AND technician_id = l_tech2;
  check_that('Reassignment cancels old visit and returns WO to ASSIGNED', l_s = 'CANCELLED' AND l_n = 1);

  sp_schedule_appointment(l_wo, l_base + 14 / 24, l_base + 15 / 24, NULL, NULL, l_appt);
  sp_cancel_appointment(l_appt);
  SELECT status INTO l_s FROM work_orders WHERE work_order_id = l_wo;
  check_that('Cancelling last visit returns WO to ASSIGNED', l_s = 'ASSIGNED');

  UPDATE work_orders SET status = 'CANCELLED' WHERE work_order_id = l_wo;
  SELECT status INTO l_s FROM service_requests WHERE request_id = l_req;
  check_that('Cancelling WO re-opens the request', l_s = 'OPEN');

  l_n := l_wo;
  l_wo := NULL;
  sp_create_work_order(l_req, 0, NULL, l_wo);
  check_that('Request can get a new WO after cancellation', l_wo IS NOT NULL AND l_wo <> l_n);

  DBMS_OUTPUT.PUT_LINE('--- Function');
  check_that('fn_wo_transition_allowed(NEW, ASSIGNED) = Y', fn_wo_transition_allowed('NEW', 'ASSIGNED') = 'Y');
  check_that('fn_wo_transition_allowed(CANCELLED, NEW) = N', fn_wo_transition_allowed('CANCELLED', 'NEW') = 'N');

  ROLLBACK TO db_tests;
  DBMS_SESSION.CLEAR_IDENTIFIER;
  DBMS_OUTPUT.PUT_LINE('----------------------------------------');
  DBMS_OUTPUT.PUT_LINE('RESULT: ' || l_pass || ' passed, ' || l_fail || ' failed (all changes rolled back)');
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK TO db_tests;
    DBMS_SESSION.CLEAR_IDENTIFIER;
    DBMS_OUTPUT.PUT_LINE('ABORTED: ' || SQLERRM);
    DBMS_OUTPUT.PUT_LINE(DBMS_UTILITY.FORMAT_ERROR_BACKTRACE);
END;
/
