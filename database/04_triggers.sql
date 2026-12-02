-- =====================================================================
-- FieldFlow | 04_triggers.sql
-- Database-level business rules. These run no matter which client
-- touches the data (Flask app, SQL Developer, another script), so the
-- rules cannot be bypassed by skipping the application.
--
--   fn_wo_transition_allowed      single source of truth for the
--                                 work-order status state machine
--   trg_wo_validate               BEFORE INSERT/UPDATE: enforce valid
--                                 transitions and completion rules
--   trg_wo_status_audit           AFTER: log every status change to
--                                 STATUS_AUDIT (required trigger #1)
--   trg_wo_sync_request           AFTER: keep the parent service
--                                 request's status in sync (trigger #2)
--   trg_appointments_no_overlap   COMPOUND: block double-booking a
--                                 technician (avoids ORA-04091)
--   trg_*_touch                   maintain updated_at columns
-- =====================================================================
SET DEFINE OFF

-- ---------------------------------------------------------------------
-- Work-order state machine
--   NEW ........ -> ASSIGNED, CANCELLED
--   ASSIGNED ... -> SCHEDULED, IN_PROGRESS, ON_HOLD, CANCELLED
--   SCHEDULED .. -> ASSIGNED, IN_PROGRESS, ON_HOLD, CANCELLED
--   IN_PROGRESS  -> ON_HOLD, COMPLETED
--   ON_HOLD .... -> ASSIGNED, IN_PROGRESS, CANCELLED
--   COMPLETED, CANCELLED are final.
-- Returns 'Y'/'N' (not BOOLEAN) so it can also be called from SQL;
-- the Flask app uses it to decide which status buttons to show.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_wo_transition_allowed (
  p_old_status IN VARCHAR2,
  p_new_status IN VARCHAR2
) RETURN VARCHAR2 DETERMINISTIC
IS
BEGIN
  RETURN CASE
    WHEN p_old_status = 'NEW'         AND p_new_status IN ('ASSIGNED', 'CANCELLED') THEN 'Y'
    WHEN p_old_status = 'ASSIGNED'    AND p_new_status IN ('SCHEDULED', 'IN_PROGRESS', 'ON_HOLD', 'CANCELLED') THEN 'Y'
    WHEN p_old_status = 'SCHEDULED'   AND p_new_status IN ('ASSIGNED', 'IN_PROGRESS', 'ON_HOLD', 'CANCELLED') THEN 'Y'
    WHEN p_old_status = 'IN_PROGRESS' AND p_new_status IN ('ON_HOLD', 'COMPLETED') THEN 'Y'
    WHEN p_old_status = 'ON_HOLD'     AND p_new_status IN ('ASSIGNED', 'IN_PROGRESS', 'CANCELLED') THEN 'Y'
    ELSE 'N'
  END;
END fn_wo_transition_allowed;
/

-- ---------------------------------------------------------------------
-- Validate work-order inserts and status changes
-- ---------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_wo_validate
BEFORE INSERT OR UPDATE ON work_orders
FOR EACH ROW
DECLARE
  l_history_count PLS_INTEGER;
BEGIN
  IF INSERTING THEN
    IF :NEW.status <> 'NEW' THEN
      RAISE_APPLICATION_ERROR(-20004, 'New work orders must start in NEW status.');
    END IF;
    RETURN;
  END IF;

  :NEW.updated_at := SYSTIMESTAMP;

  IF :NEW.status <> :OLD.status THEN
    IF fn_wo_transition_allowed(:OLD.status, :NEW.status) = 'N' THEN
      RAISE_APPLICATION_ERROR(-20004,
        'Invalid status change for WO-' || LPAD(:OLD.work_order_id, 5, '0') || ': ' ||
        :OLD.status || ' -> ' || :NEW.status || '.');
    END IF;

    IF :NEW.status = 'COMPLETED' THEN
      -- Completed work must have a service-history record. Only
      -- sp_complete_work_order creates one, so a plain
      -- "UPDATE work_orders SET status = 'COMPLETED'" is rejected.
      SELECT COUNT(*) INTO l_history_count
        FROM service_history
       WHERE work_order_id = :NEW.work_order_id;
      IF l_history_count = 0 THEN
        RAISE_APPLICATION_ERROR(-20010,
          'A work order can only be completed with a work summary (use sp_complete_work_order).');
      END IF;
      :NEW.completed_at := NVL(:NEW.completed_at, SYSTIMESTAMP);
    END IF;

    IF :NEW.status = 'ASSIGNED' AND :NEW.assigned_at IS NULL THEN
      :NEW.assigned_at := SYSTIMESTAMP;
    END IF;
  END IF;
END trg_wo_validate;
/

-- ---------------------------------------------------------------------
-- REQUIRED TRIGGER #1: record every work-order status change.
-- changed_by = the application user, passed from Flask through
-- python-oracledb's connection.client_identifier; falls back to the
-- database user when the change comes from SQL Developer.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_wo_status_audit
AFTER INSERT OR UPDATE OF status ON work_orders
FOR EACH ROW
WHEN (OLD.status IS NULL OR NEW.status <> OLD.status)
BEGIN
  INSERT INTO status_audit (work_order_id, old_status, new_status, changed_by, db_user, changed_at)
  VALUES (:NEW.work_order_id,
          :OLD.status,
          :NEW.status,
          NVL(SYS_CONTEXT('USERENV', 'CLIENT_IDENTIFIER'), SYS_CONTEXT('USERENV', 'SESSION_USER')),
          SYS_CONTEXT('USERENV', 'SESSION_USER'),
          SYSTIMESTAMP);
END trg_wo_status_audit;
/

-- ---------------------------------------------------------------------
-- REQUIRED TRIGGER #2: keep the customer's service request in step
-- with its work order (operational record maintenance).
--   work order created/active  -> request IN_PROGRESS
--   work order COMPLETED       -> request RESOLVED (+ resolved_at)
--   work order CANCELLED       -> request back to OPEN
-- ---------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_wo_sync_request
AFTER INSERT OR UPDATE OF status ON work_orders
FOR EACH ROW
BEGIN
  IF :NEW.status = 'COMPLETED' THEN
    UPDATE service_requests
       SET status = 'RESOLVED', resolved_at = SYSTIMESTAMP
     WHERE request_id = :NEW.request_id;
  ELSIF :NEW.status = 'CANCELLED' THEN
    UPDATE service_requests
       SET status = 'OPEN'
     WHERE request_id = :NEW.request_id
       AND status = 'IN_PROGRESS';
  ELSE
    UPDATE service_requests
       SET status = 'IN_PROGRESS'
     WHERE request_id = :NEW.request_id
       AND status = 'OPEN';
  END IF;
END trg_wo_sync_request;
/

-- ---------------------------------------------------------------------
-- Prevent overlapping appointments for the same technician.
-- A normal row trigger cannot query APPOINTMENTS while it is being
-- changed (ORA-04091 mutating table). A COMPOUND trigger collects the
-- affected rows, then checks them once the statement has finished.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_appointments_no_overlap
FOR INSERT OR UPDATE ON appointments
COMPOUND TRIGGER

  TYPE t_id_list IS TABLE OF appointments.appointment_id%TYPE INDEX BY PLS_INTEGER;
  g_changed t_id_list;

  BEFORE EACH ROW IS
    l_wo_technician work_orders.technician_id%TYPE;
  BEGIN
    IF UPDATING THEN
      :NEW.updated_at := SYSTIMESTAMP;
    END IF;
    IF :NEW.status = 'SCHEDULED' THEN
      SELECT technician_id INTO l_wo_technician
        FROM work_orders
       WHERE work_order_id = :NEW.work_order_id;
      IF l_wo_technician IS NULL OR l_wo_technician <> :NEW.technician_id THEN
        RAISE_APPLICATION_ERROR(-20006,
          'The appointment technician must be the technician assigned to the work order.');
      END IF;
    END IF;
  END BEFORE EACH ROW;

  AFTER EACH ROW IS
  BEGIN
    IF :NEW.status = 'SCHEDULED' THEN
      g_changed(g_changed.COUNT + 1) := :NEW.appointment_id;
    END IF;
  END AFTER EACH ROW;

  AFTER STATEMENT IS
    l_tech      appointments.technician_id%TYPE;
    l_start     appointments.scheduled_start%TYPE;
    l_end       appointments.scheduled_end%TYPE;
    l_conflicts PLS_INTEGER;
  BEGIN
    FOR i IN 1 .. g_changed.COUNT LOOP
      SELECT technician_id, scheduled_start, scheduled_end
        INTO l_tech, l_start, l_end
        FROM appointments
       WHERE appointment_id = g_changed(i);

      SELECT COUNT(*) INTO l_conflicts
        FROM appointments a
       WHERE a.technician_id  = l_tech
         AND a.status         = 'SCHEDULED'
         AND a.appointment_id <> g_changed(i)
         AND a.scheduled_start < l_end
         AND a.scheduled_end   > l_start;

      IF l_conflicts > 0 THEN
        RAISE_APPLICATION_ERROR(-20005,
          'This technician already has an appointment that overlaps ' ||
          TO_CHAR(l_start, 'Mon DD HH24:MI') || ' - ' || TO_CHAR(l_end, 'HH24:MI') || '.');
      END IF;
    END LOOP;
  END AFTER STATEMENT;

END trg_appointments_no_overlap;
/

-- ---------------------------------------------------------------------
-- Maintain updated_at on the remaining tables
-- ---------------------------------------------------------------------
CREATE OR REPLACE TRIGGER trg_users_touch
BEFORE UPDATE ON users FOR EACH ROW
BEGIN
  :NEW.updated_at := SYSTIMESTAMP;
END;
/

CREATE OR REPLACE TRIGGER trg_customers_touch
BEFORE UPDATE ON customers FOR EACH ROW
BEGIN
  :NEW.updated_at := SYSTIMESTAMP;
END;
/

CREATE OR REPLACE TRIGGER trg_leads_touch
BEFORE UPDATE ON leads FOR EACH ROW
BEGIN
  :NEW.updated_at := SYSTIMESTAMP;
END;
/

CREATE OR REPLACE TRIGGER trg_technicians_touch
BEFORE UPDATE ON technicians FOR EACH ROW
BEGIN
  :NEW.updated_at := SYSTIMESTAMP;
END;
/

CREATE OR REPLACE TRIGGER trg_requests_touch
BEFORE UPDATE ON service_requests FOR EACH ROW
BEGIN
  :NEW.updated_at := SYSTIMESTAMP;
END;
/
