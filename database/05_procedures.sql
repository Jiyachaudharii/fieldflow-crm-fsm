-- =====================================================================
-- FieldFlow | 05_procedures.sql
-- Stored procedures for the core field-service workflow.
--
-- Transaction design: procedures do NOT commit. The caller (Flask or
-- SQL Developer) owns the transaction. Each procedure sets a SAVEPOINT
-- first and rolls back to it on any error, so a failed call never
-- leaves half-finished work behind, even inside a larger transaction.
--
-- Application error codes (RAISE_APPLICATION_ERROR):
--   -20001 work order not found          -20007 not eligible to complete
--   -20002 technician unavailable        -20008 request not eligible
--   -20003 cannot assign in this state   -20009 missing work summary
--   -20004 invalid status transition     -20010 completed w/o history
--   -20005 appointment overlap           -20011 invalid amount/rating
--   -20006 invalid appointment           -20012 appointment not found
-- =====================================================================
SET DEFINE OFF

-- ---------------------------------------------------------------------
-- Convert an OPEN service request into a work order
-- ---------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_create_work_order (
  p_request_id     IN  service_requests.request_id%TYPE,
  p_estimated_cost IN  work_orders.estimated_cost%TYPE,
  p_created_by     IN  users.user_id%TYPE,
  p_work_order_id  OUT work_orders.work_order_id%TYPE
) IS
  l_status service_requests.status%TYPE;
BEGIN
  SAVEPOINT sp_create_work_order;

  BEGIN
    SELECT status INTO l_status
      FROM service_requests
     WHERE request_id = p_request_id
       FOR UPDATE;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20008, 'Service request ' || p_request_id || ' does not exist.');
  END;

  IF l_status <> 'OPEN' THEN
    RAISE_APPLICATION_ERROR(-20008,
      'Only OPEN service requests can be converted into a work order (current status: ' || l_status || ').');
  END IF;

  IF p_estimated_cost IS NULL OR p_estimated_cost < 0 THEN
    RAISE_APPLICATION_ERROR(-20011, 'Estimated cost must be zero or greater.');
  END IF;

  INSERT INTO work_orders (request_id, status, estimated_cost, created_by)
  VALUES (p_request_id, 'NEW', p_estimated_cost, p_created_by)
  RETURNING work_order_id INTO p_work_order_id;

EXCEPTION
  WHEN DUP_VAL_ON_INDEX THEN
    ROLLBACK TO sp_create_work_order;
    RAISE_APPLICATION_ERROR(-20008, 'This service request already has an active work order.');
  WHEN OTHERS THEN
    ROLLBACK TO sp_create_work_order;
    RAISE;
END sp_create_work_order;
/

-- ---------------------------------------------------------------------
-- REQUIRED PROCEDURE #1: assign (or reassign) a technician
-- ---------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_assign_technician (
  p_work_order_id IN work_orders.work_order_id%TYPE,
  p_technician_id IN technicians.technician_id%TYPE
) IS
  l_status        work_orders.status%TYPE;
  l_current_tech  work_orders.technician_id%TYPE;
  l_availability  technicians.availability%TYPE;
  l_is_active     users.is_active%TYPE;
  l_tech_name     users.full_name%TYPE;
BEGIN
  SAVEPOINT sp_assign_technician;

  -- Lock the work order so two dispatchers cannot assign it at once
  BEGIN
    SELECT status, technician_id
      INTO l_status, l_current_tech
      FROM work_orders
     WHERE work_order_id = p_work_order_id
       FOR UPDATE;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20001, 'Work order ' || p_work_order_id || ' does not exist.');
  END;

  IF l_status NOT IN ('NEW', 'ASSIGNED', 'SCHEDULED', 'ON_HOLD') THEN
    RAISE_APPLICATION_ERROR(-20003,
      'A technician cannot be assigned while the work order is ' || l_status || '.');
  END IF;

  BEGIN
    SELECT t.availability, u.is_active, u.full_name
      INTO l_availability, l_is_active, l_tech_name
      FROM technicians t
      JOIN users u ON u.user_id = t.user_id
     WHERE t.technician_id = p_technician_id;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20002, 'Technician ' || p_technician_id || ' does not exist.');
  END;

  IF l_is_active = 'N' THEN
    RAISE_APPLICATION_ERROR(-20002, l_tech_name || ' is an inactive user and cannot receive work.');
  END IF;

  IF l_availability IN ('OFF_DUTY', 'ON_LEAVE') THEN
    RAISE_APPLICATION_ERROR(-20002,
      l_tech_name || ' is currently ' || REPLACE(l_availability, '_', ' ') || ' and cannot be assigned.');
  END IF;

  IF l_current_tech = p_technician_id THEN
    RAISE_APPLICATION_ERROR(-20003, 'This work order is already assigned to ' || l_tech_name || '.');
  END IF;

  -- Reassignment: the previous technician's visits no longer apply
  IF l_current_tech IS NOT NULL THEN
    UPDATE appointments
       SET status = 'CANCELLED',
           notes  = SUBSTR(NVL2(notes, notes || ' | ', '') || 'Cancelled: work order reassigned', 1, 500)
     WHERE work_order_id = p_work_order_id
       AND status = 'SCHEDULED';
  END IF;

  UPDATE work_orders
     SET technician_id = p_technician_id,
         status        = 'ASSIGNED',
         assigned_at   = SYSTIMESTAMP
   WHERE work_order_id = p_work_order_id;

EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK TO sp_assign_technician;
    RAISE;
END sp_assign_technician;
/

-- ---------------------------------------------------------------------
-- Schedule a visit. The overlap rule itself lives in the trigger
-- trg_appointments_no_overlap; this procedure validates the request,
-- serialises scheduling per technician, and advances the work order.
-- ---------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_schedule_appointment (
  p_work_order_id  IN  work_orders.work_order_id%TYPE,
  p_start          IN  appointments.scheduled_start%TYPE,
  p_end            IN  appointments.scheduled_end%TYPE,
  p_notes          IN  appointments.notes%TYPE,
  p_created_by     IN  users.user_id%TYPE,
  p_appointment_id OUT appointments.appointment_id%TYPE
) IS
  l_status  work_orders.status%TYPE;
  l_tech    work_orders.technician_id%TYPE;
  l_lock    technicians.technician_id%TYPE;
BEGIN
  SAVEPOINT sp_schedule_appointment;

  BEGIN
    SELECT status, technician_id
      INTO l_status, l_tech
      FROM work_orders
     WHERE work_order_id = p_work_order_id
       FOR UPDATE;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20001, 'Work order ' || p_work_order_id || ' does not exist.');
  END;

  IF l_status NOT IN ('ASSIGNED', 'SCHEDULED') THEN
    RAISE_APPLICATION_ERROR(-20006,
      'Visits can only be scheduled for ASSIGNED or SCHEDULED work orders (current status: ' || l_status || ').');
  END IF;

  IF p_start IS NULL OR p_end IS NULL OR p_end <= p_start THEN
    RAISE_APPLICATION_ERROR(-20006, 'The appointment end time must be after the start time.');
  END IF;

  IF p_end > p_start + INTERVAL '12' HOUR THEN
    RAISE_APPLICATION_ERROR(-20006, 'A single appointment cannot be longer than 12 hours.');
  END IF;

  -- Serialise scheduling for this technician so two dispatchers
  -- booking the same slot at the same moment cannot both succeed.
  SELECT technician_id INTO l_lock
    FROM technicians
   WHERE technician_id = l_tech
     FOR UPDATE;

  INSERT INTO appointments (work_order_id, technician_id, scheduled_start, scheduled_end,
                            status, notes, created_by)
  VALUES (p_work_order_id, l_tech, p_start, p_end, 'SCHEDULED', p_notes, p_created_by)
  RETURNING appointment_id INTO p_appointment_id;

  IF l_status = 'ASSIGNED' THEN
    UPDATE work_orders SET status = 'SCHEDULED' WHERE work_order_id = p_work_order_id;
  END IF;

EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK TO sp_schedule_appointment;
    RAISE;
END sp_schedule_appointment;
/

-- ---------------------------------------------------------------------
-- Cancel a visit; if it was the last one, the work order goes back
-- to ASSIGNED so the dispatcher knows it needs rescheduling.
-- ---------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_cancel_appointment (
  p_appointment_id IN appointments.appointment_id%TYPE
) IS
  l_status     appointments.status%TYPE;
  l_wo_id      appointments.work_order_id%TYPE;
  l_remaining  PLS_INTEGER;
BEGIN
  SAVEPOINT sp_cancel_appointment;

  BEGIN
    SELECT status, work_order_id
      INTO l_status, l_wo_id
      FROM appointments
     WHERE appointment_id = p_appointment_id
       FOR UPDATE;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20012, 'Appointment ' || p_appointment_id || ' does not exist.');
  END;

  IF l_status <> 'SCHEDULED' THEN
    RAISE_APPLICATION_ERROR(-20012, 'Only scheduled appointments can be cancelled (current status: ' || l_status || ').');
  END IF;

  UPDATE appointments SET status = 'CANCELLED' WHERE appointment_id = p_appointment_id;

  SELECT COUNT(*) INTO l_remaining
    FROM appointments
   WHERE work_order_id = l_wo_id
     AND status = 'SCHEDULED';

  IF l_remaining = 0 THEN
    UPDATE work_orders
       SET status = 'ASSIGNED'
     WHERE work_order_id = l_wo_id
       AND status = 'SCHEDULED';
  END IF;

EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK TO sp_cancel_appointment;
    RAISE;
END sp_cancel_appointment;
/

-- ---------------------------------------------------------------------
-- REQUIRED PROCEDURE #2: complete a work order and record history.
-- The history row is written FIRST, because trg_wo_validate refuses
-- to mark a work order COMPLETED unless that history row exists.
-- ---------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE sp_complete_work_order (
  p_work_order_id   IN  work_orders.work_order_id%TYPE,
  p_work_summary    IN  service_history.work_summary%TYPE,
  p_actual_cost     IN  work_orders.actual_cost%TYPE,
  p_labor_hours     IN  work_orders.labor_hours%TYPE,
  p_customer_rating IN  service_history.customer_rating%TYPE,
  p_history_id      OUT service_history.history_id%TYPE
) IS
  l_status work_orders.status%TYPE;
  l_tech   work_orders.technician_id%TYPE;
  l_now    TIMESTAMP := SYSTIMESTAMP;
BEGIN
  SAVEPOINT sp_complete_work_order;

  BEGIN
    SELECT status, technician_id
      INTO l_status, l_tech
      FROM work_orders
     WHERE work_order_id = p_work_order_id
       FOR UPDATE;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20001, 'Work order ' || p_work_order_id || ' does not exist.');
  END;

  IF l_status <> 'IN_PROGRESS' THEN
    RAISE_APPLICATION_ERROR(-20007,
      'Only IN_PROGRESS work orders can be completed (current status: ' || l_status || ').');
  END IF;

  IF p_work_summary IS NULL OR LENGTH(TRIM(p_work_summary)) < 10 THEN
    RAISE_APPLICATION_ERROR(-20009, 'Please describe the work performed (at least 10 characters).');
  END IF;

  IF p_actual_cost IS NULL OR p_actual_cost < 0 THEN
    RAISE_APPLICATION_ERROR(-20011, 'Final cost must be zero or greater.');
  END IF;

  IF p_labor_hours IS NOT NULL AND (p_labor_hours <= 0 OR p_labor_hours > 100) THEN
    RAISE_APPLICATION_ERROR(-20011, 'Labor hours must be between 0 and 100.');
  END IF;

  IF p_customer_rating IS NOT NULL AND p_customer_rating NOT BETWEEN 1 AND 5 THEN
    RAISE_APPLICATION_ERROR(-20011, 'Customer rating must be between 1 and 5.');
  END IF;

  INSERT INTO service_history (work_order_id, technician_id, work_summary, labor_hours,
                               final_cost, customer_rating, completed_at)
  VALUES (p_work_order_id, l_tech, TRIM(p_work_summary), p_labor_hours,
          p_actual_cost, p_customer_rating, l_now)
  RETURNING history_id INTO p_history_id;

  UPDATE work_orders
     SET status       = 'COMPLETED',
         actual_cost  = p_actual_cost,
         labor_hours  = p_labor_hours,
         completed_at = l_now
   WHERE work_order_id = p_work_order_id;

  UPDATE appointments
     SET status = 'COMPLETED'
   WHERE work_order_id = p_work_order_id
     AND status = 'SCHEDULED';

EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK TO sp_complete_work_order;
    RAISE;
END sp_complete_work_order;
/
