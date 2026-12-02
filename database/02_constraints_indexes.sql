-- =====================================================================
-- FieldFlow | 02_constraints_indexes.sql
-- Foreign keys (referential integrity) and performance indexes.
-- Note: Oracle does NOT automatically index foreign-key columns, so
-- every FK used in joins/filters gets an explicit index below.
-- =====================================================================
SET DEFINE OFF

-- ---------- Foreign keys ----------
ALTER TABLE customers ADD CONSTRAINT fk_customers_created_by
  FOREIGN KEY (created_by) REFERENCES users (user_id) ON DELETE SET NULL;

ALTER TABLE leads ADD CONSTRAINT fk_leads_owner
  FOREIGN KEY (owner_user_id) REFERENCES users (user_id) ON DELETE SET NULL;
ALTER TABLE leads ADD CONSTRAINT fk_leads_customer
  FOREIGN KEY (customer_id) REFERENCES customers (customer_id);

ALTER TABLE interactions ADD CONSTRAINT fk_interactions_customer
  FOREIGN KEY (customer_id) REFERENCES customers (customer_id) ON DELETE CASCADE;
ALTER TABLE interactions ADD CONSTRAINT fk_interactions_user
  FOREIGN KEY (user_id) REFERENCES users (user_id);

ALTER TABLE technicians ADD CONSTRAINT fk_technicians_user
  FOREIGN KEY (user_id) REFERENCES users (user_id);

ALTER TABLE service_requests ADD CONSTRAINT fk_requests_customer
  FOREIGN KEY (customer_id) REFERENCES customers (customer_id);
ALTER TABLE service_requests ADD CONSTRAINT fk_requests_created_by
  FOREIGN KEY (created_by) REFERENCES users (user_id) ON DELETE SET NULL;

ALTER TABLE work_orders ADD CONSTRAINT fk_wo_request
  FOREIGN KEY (request_id) REFERENCES service_requests (request_id);
ALTER TABLE work_orders ADD CONSTRAINT fk_wo_technician
  FOREIGN KEY (technician_id) REFERENCES technicians (technician_id);
ALTER TABLE work_orders ADD CONSTRAINT fk_wo_created_by
  FOREIGN KEY (created_by) REFERENCES users (user_id) ON DELETE SET NULL;

ALTER TABLE appointments ADD CONSTRAINT fk_appt_work_order
  FOREIGN KEY (work_order_id) REFERENCES work_orders (work_order_id);
ALTER TABLE appointments ADD CONSTRAINT fk_appt_technician
  FOREIGN KEY (technician_id) REFERENCES technicians (technician_id);
ALTER TABLE appointments ADD CONSTRAINT fk_appt_created_by
  FOREIGN KEY (created_by) REFERENCES users (user_id) ON DELETE SET NULL;

ALTER TABLE service_history ADD CONSTRAINT fk_history_work_order
  FOREIGN KEY (work_order_id) REFERENCES work_orders (work_order_id);
ALTER TABLE service_history ADD CONSTRAINT fk_history_technician
  FOREIGN KEY (technician_id) REFERENCES technicians (technician_id);

ALTER TABLE status_audit ADD CONSTRAINT fk_audit_work_order
  FOREIGN KEY (work_order_id) REFERENCES work_orders (work_order_id);

-- ---------- Business-rule index ----------
-- Only ONE non-cancelled work order per service request.
-- Rows whose expression is NULL (cancelled orders) are not indexed,
-- so a request can get a fresh work order after a cancellation.
CREATE UNIQUE INDEX ux_wo_active_request
  ON work_orders (CASE WHEN status <> 'CANCELLED' THEN request_id END);

-- ---------- Performance indexes ----------
CREATE INDEX ix_customers_name_upper ON customers (UPPER(customer_name));
CREATE INDEX ix_customers_created_by ON customers (created_by);
CREATE INDEX ix_leads_status         ON leads (status);
CREATE INDEX ix_leads_owner          ON leads (owner_user_id);
CREATE INDEX ix_leads_customer       ON leads (customer_id);
CREATE INDEX ix_interactions_cust    ON interactions (customer_id, interaction_at);
CREATE INDEX ix_interactions_user    ON interactions (user_id);
CREATE INDEX ix_requests_customer    ON service_requests (customer_id);
CREATE INDEX ix_requests_status_prio ON service_requests (status, priority);
CREATE INDEX ix_requests_created_by  ON service_requests (created_by);
CREATE INDEX ix_wo_request           ON work_orders (request_id);
CREATE INDEX ix_wo_tech_status       ON work_orders (technician_id, status);
CREATE INDEX ix_wo_status            ON work_orders (status);
CREATE INDEX ix_wo_created_by        ON work_orders (created_by);
CREATE INDEX ix_appt_tech_window     ON appointments (technician_id, scheduled_start, scheduled_end);
CREATE INDEX ix_appt_work_order      ON appointments (work_order_id);
CREATE INDEX ix_appt_created_by      ON appointments (created_by);
CREATE INDEX ix_history_technician   ON service_history (technician_id);
CREATE INDEX ix_history_completed    ON service_history (completed_at);
CREATE INDEX ix_audit_wo_time        ON status_audit (work_order_id, changed_at);
