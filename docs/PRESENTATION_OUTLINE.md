# FieldFlow: 15-minute presentation outline

Fourteen slides plus a live demo. Times are targets; the demo is the part to protect.
Suggested speakers: **M1** = database lead, **M2** = backend lead, **M3** = product/UI lead.

| # | Slide | Time | Speaker | Content & speaker notes |
|---|---|---|---|---|
| 1 | **Title** | 0:20 | M3 | FieldFlow: CRM & Field Service Management on Oracle. Team names, course. Dashboard screenshot as background. |
| 2 | **Problem statement** | 1:00 | M3 | A 15-tech IT/HVAC company: customers in spreadsheets, requests in email, dispatch by phone, calendar for visits, paper for completed work. Results: double-booking, no audit trail, no view of workload or revenue. |
| 3 | **Solution & users** | 0:45 | M3 | One system covering customer → request → work order → assign → schedule → complete → report. Three roles: Admin, Dispatcher, Technician. |
| 4 | **Requirements** | 1:00 | M1 | The 8 business rules (one per row) and where each is enforced (constraint, trigger, procedure). Use the table from report §3. |
| 5 | **Architecture** | 1:00 | M2 | Browser → Flask (blueprints / services / db.py) → python-oracledb Thin → Oracle (tables, views, triggers, procedures). Key idea: **the database owns the rules**. |
| 6 | **ERD (Crow's Foot)** | 1:15 | M1 | `docs/ERD.png`. Walk the main path: CUSTOMERS 1:N SERVICE_REQUESTS 1:N WORK_ORDERS 1:N APPOINTMENTS; WORK_ORDERS 1:0..1 SERVICE_HISTORY; 1:N STATUS_AUDIT. USERS 1:0..1 TECHNICIANS. |
| 7 | **Database implementation** | 1:00 | M1 | 10 tables, 17 FKs, 30 CHECKs, 21 indexes, 6 views. Highlight the function-based unique index (only one *active* work order per request) and FK indexes. |
| 8 | **Explicit cursor** | 1:00 | M1 | `sp_technician_performance_report`: parameterised cursor, OPEN/FETCH/%NOTFOUND/%ROWCOUNT/CLOSE, %ISOPEN in handler. Show output (screenshot 13). Same procedure feeds the Reports page. |
| 9 | **Triggers** | 1:15 | M1 | `trg_wo_status_audit` (audit with real app user via CLIENT_IDENTIFIER), `trg_wo_sync_request`, `trg_wo_validate` (state machine), compound `trg_appointments_no_overlap` (why compound: ORA-04091 mutating table). |
| 10 | **Stored procedures** | 1:00 | M2 | `sp_assign_technician`, `sp_complete_work_order`: IN/OUT params, FOR UPDATE locks, RAISE_APPLICATION_ERROR codes, SAVEPOINT rollback, no COMMIT inside. Show the ~10-line excerpt. |
| 11 | **Backend & security** | 0:45 | M2 | Connection pool, bind variables only, @transactional, ORA error → friendly message, scrypt hashing, CSRF, role and record-level access. |
| 12 | **LIVE DEMO** | 3:00 | M3 drives, M2 narrates | See script below. |
| 13 | **Results & testing** | 0:45 | M2 | 36/36 PL/SQL tests, 28/28 pytest integration tests incl. the full 12-step workflow. Lessons learned. Limitations. |
| 14 | **Future work & references** | 0:30 | M3 | Multi-tenancy, invoicing, notifications, customer portal, hosted demo. APA references from the report. Q&A. |

## Live demo script (3 minutes)

Before presenting: run `./scripts/setup_db.sh` (fresh seed data), `python run.py`, and open two browser windows (normal + private) on http://127.0.0.1:5050.

1. **Admin** window: Dashboard (point out the KPIs come from `v_dashboard_kpis`). Then **Customers → Add customer**.
2. On the new customer: **New service request**, priority High.
3. **Convert to work order** → **Assign** Daniel Ortiz → **Schedule visit** tomorrow 10:00–12:00.
4. Schedule another visit tomorrow 11:00–13:00. The red message comes from the Oracle trigger (ORA-20005).
5. **Technician** window (private): sign in as `tech@fieldflow.demo`. The job is in *My Jobs*. Click **Start job**, then fill in **Complete this job** and submit.
6. Back in the **Admin** window: refresh the work order to show the **Status history** with each step and who did it. Then **Dashboard**: completed count and activity feed updated. Then **Reports**: cursor output.

Backup if anything fails: screenshots in `docs/screenshots/` cover every step.

## Team split (who built what, and who can explain it)

| Member | Owns | Must also be able to explain |
|---|---|---|
| M1, Database lead | `database/` scripts 01–09, ERD, SQL Developer screenshots | How Flask calls the procedures |
| M2, Application developer | `app/db.py`, `services/`, `blueprints/`, auth/RBAC, `tests/` | The trigger and procedure logic |
| M3, Product & UI lead | `templates/`, `static/`, screenshots, report formatting, slides | The ERD and the workflow end to end |
