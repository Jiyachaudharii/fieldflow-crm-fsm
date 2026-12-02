# FieldFlow — CRM & Field Service Management

**One platform for small service businesses to manage customers, service requests, technicians, work orders, scheduling and operational reporting.**

Built with **Oracle Database (SQL + PL/SQL)**, **Python Flask** and **Bootstrap 5**. The core business rules (status workflow, audit trail, double-booking prevention, service history) are enforced **inside Oracle** with triggers and stored procedures, so they hold no matter which client touches the data.

![Dashboard](docs/screenshots/02_dashboard.png)

---

## The problem

A typical 10–20 technician IT, HVAC or repair business runs on spreadsheets for customers, email for service requests, phone calls for dispatch, a shared calendar for visits and paper for completed work. Nothing is connected: jobs get double-booked, nobody knows who changed what, and the owner can't see workload or revenue without rebuilding a spreadsheet.

FieldFlow puts that whole workflow in one system:

```
Customer calls ─► Service request ─► Work order ─► Assign technician ─► Schedule visit
                                                                            │
     Dashboard & reports ◄── Service history ◄── Complete job ◄── Technician starts job
```

## Features

| Module | What users can do |
|---|---|
| **Authentication** | Sign in/out, scrypt password hashing, 8-hour sessions, CSRF protection, change password |
| **Roles** | **Admin** (everything), **Dispatcher** (CRM + operations), **Technician** (only their own jobs and visits) |
| **CRM** | Customers (search, filter, edit, delete-with-integrity-check), customer profile with full history, leads pipeline with one-click conversion to customer, interaction log |
| **Service requests** | Log problems with priority and channel, filter by status/priority, convert to a work order |
| **Work orders** | Assign/reassign technicians, status workflow with enforced transitions, estimates, completion with work summary, cost, hours and rating, full audit timeline |
| **Technicians** | Register technicians (login + profile), availability, workload, completion rate, revenue, ratings |
| **Scheduling** | Weekly dispatch board (technicians × days), visit list, schedule / reschedule / cancel — overlapping visits are rejected by the database |
| **Service history** | Searchable record of all completed work with totals |
| **Dashboard & reports** | KPIs, monthly revenue, status mix, workload, "needs attention" queue, live activity feed, and the PL/SQL explicit-cursor performance report — all from Oracle queries, nothing hard-coded |

## Screenshots

| | |
|---|---|
| ![Work order](docs/screenshots/07_work_order_in_progress.png) **Work order** — lifecycle stepper, completion form, audit trail | ![Schedule](docs/screenshots/10_schedule_board.png) **Dispatch board** — technicians × days |
| ![Reports](docs/screenshots/13_reports_cursor.png) **Reports** — live output of the PL/SQL cursor procedure | ![Technician](docs/screenshots/15_technician_dashboard.png) **Technician view** — only their own work |
| ![Customer](docs/screenshots/04_customer_detail.png) **Customer 360** — requests, history, interactions | ![Login](docs/screenshots/01_login.png) **Sign in** with demo accounts |

More in [`docs/screenshots/`](docs/screenshots).

## Architecture

```
Browser (Bootstrap 5, Chart.js, vanilla JS)
   │  HTML forms + CSRF token
   ▼
Flask app ── blueprints/ (routes: parse request, check role, render)
   │          services/   (business logic + validation, one module per domain)
   │          db.py       (connection pool, bind variables, transactions, error translation)
   ▼  python-oracledb (Thin mode) · client_identifier = logged-in user's email
Oracle Database
   ├─ 10 tables with PK / FK / UNIQUE / CHECK / NOT NULL / defaults + 21 indexes
   ├─ 6 views (work-order details, history, workload, monthly revenue, customer summary, KPIs)
   ├─ 1 function  fn_wo_transition_allowed   (the status state machine)
   ├─ 9 triggers  incl. audit, request sync, compound no-overlap trigger
   └─ 6 procedures incl. explicit-cursor report
```

Design decisions worth knowing:

* **The database owns the rules.** Flask validates input for friendly messages, but Oracle is the source of truth. A direct `UPDATE work_orders SET status = 'COMPLETED'` from SQL Developer is rejected, exactly like a bad request from the UI.
* **One state machine.** `fn_wo_transition_allowed` defines legal status moves. The trigger uses it to reject bad changes, and the UI asks it which buttons to show.
* **Auditing knows the app user.** Flask sets `connection.client_identifier` to the signed-in user's email; `trg_wo_status_audit` stores it in `STATUS_AUDIT.changed_by`.
* **Procedures never commit.** Each one sets a `SAVEPOINT` and rolls back to it on error. The caller owns the transaction (Flask commits once per action).
* **No mutating-table errors.** The overlap rule is a **compound trigger**: it collects changed rows, then checks them after the statement.
* **Active-work-order uniqueness** is a function-based unique index:
  `CREATE UNIQUE INDEX ux_wo_active_request ON work_orders (CASE WHEN status <> 'CANCELLED' THEN request_id END)`.

### Work-order lifecycle

| From | Allowed next statuses | How |
|---|---|---|
| `NEW` | ASSIGNED, CANCELLED | `sp_assign_technician` |
| `ASSIGNED` | SCHEDULED, IN_PROGRESS, ON_HOLD, CANCELLED | `sp_schedule_appointment` / technician starts job |
| `SCHEDULED` | IN_PROGRESS, ASSIGNED, ON_HOLD, CANCELLED | last visit cancelled → back to ASSIGNED |
| `IN_PROGRESS` | ON_HOLD, COMPLETED | completion **only** through `sp_complete_work_order` |
| `ON_HOLD` | IN_PROGRESS, ASSIGNED, CANCELLED | resume, or reassign |
| `COMPLETED`, `CANCELLED` | — (final) | |

## Database

### ERD (Crow's Foot)

![ERD](docs/ERD.png)

<details><summary>Mermaid source (renders on GitHub)</summary>

See [`docs/erd.mmd`](docs/erd.mmd).
</details>

### Oracle SQL / PL/SQL objects

| Object | Type | Purpose |
|---|---|---|
| `sp_technician_performance_report` | Procedure, **explicit cursor** | Parameterised cursor with `OPEN / FETCH / CLOSE`, `%NOTFOUND`, `%ROWCOUNT`, `%ISOPEN`. Per-technician totals, completion %, revenue. Shown live on the Reports page. |
| `trg_wo_status_audit` | **Trigger** | Writes every work-order status change to `STATUS_AUDIT` with the app user. |
| `trg_wo_sync_request` | **Trigger** | Keeps the parent service request in step (`IN_PROGRESS` / `RESOLVED` / back to `OPEN`). |
| `trg_wo_validate` | Trigger | Rejects illegal transitions (ORA-20004) and completion without a history record (ORA-20010). |
| `trg_appointments_no_overlap` | Compound trigger | Blocks double-booking a technician (ORA-20005) on insert **and** update. |
| `sp_assign_technician` | **Procedure** | Validates state and availability, locks the row, cancels old visits on reassignment. |
| `sp_complete_work_order` | **Procedure** | Validates, writes `SERVICE_HISTORY`, completes the order and its visits. |
| `sp_create_work_order`, `sp_schedule_appointment`, `sp_cancel_appointment` | Procedures | Rest of the workflow; scheduling locks the technician row to serialise concurrent bookings. |
| `v_*` | 6 views | Joins (`INNER` / `LEFT`), aggregates, `GROUP BY`, scalar subqueries. |

Scripts live in [`database/`](database) and run in order:

| Script | Contents |
|---|---|
| `00_drop_all.sql` | Drops **only** FieldFlow objects (safe on a shared school schema) |
| `01_schema.sql` | 10 tables with PK, NOT NULL, UNIQUE, CHECK, defaults |
| `02_constraints_indexes.sql` | 17 foreign keys, function-based unique index, 20 performance indexes |
| `03_views.sql` | 6 views |
| `04_triggers.sql` | State-machine function and 9 triggers |
| `05_procedures.sql` | 5 workflow procedures |
| `06_cursor_report.sql` | Explicit-cursor report procedure |
| `07_seed_data.sql` | Fictional demo company: 9 users, 24 customers, 10 leads, 44 requests, 40 work orders driven through the real procedures |
| `08_test_queries.sql` | Showcase queries: joins, GROUP BY/HAVING, subqueries, views, DML |
| `09_db_tests.sql` | 36 automated PASS/FAIL database tests (rolled back) |
| `run_all.sql` | Runs 00 → 07 and 09 |

## Getting started

### Prerequisites
* Python 3.11+ (developed on 3.13)
* An Oracle Database 12c+ you can create tables in. The easiest option is the included Docker setup (Oracle Database 23ai Free; runs natively on Apple Silicon and x86). A school or cloud Oracle account works too.
* Docker Desktop (only for the local database)

### 1. Clone and install
```bash
git clone https://github.com/Jiyachaudharii/fieldflow-crm-fsm.git
cd fieldflow-crm-fsm
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then edit .env and set real passwords + FLASK_SECRET_KEY
```

### 2. Create the database

**Option A: local Docker Oracle (recommended)**
```bash
./scripts/setup_db.sh        # starts Oracle, builds schema, seeds data, runs DB tests
```
The first start takes about a minute. You should see `RESULT: 36 passed, 0 failed`.

**Option B: existing Oracle (school server, Oracle Cloud, SQL Developer)**
Set `ORACLE_USER`, `ORACLE_PASSWORD` and `ORACLE_DSN` (`host:port/service_name`) in `.env`. Then either run `@run_all.sql` from the `database/` folder in SQL*Plus or SQLcl, or open each numbered script in SQL Developer and press **F5 (Run Script)** in order 00 → 07.

### 3. Run
```bash
python run.py
```
Open **http://127.0.0.1:5050**. (Port 5000 is taken by AirPlay on macOS. Set `PORT=` to change it.)

### Demo accounts
All seed data is fictional. Password for every demo user: **`FieldFlow2026!`**

| Role | Email |
|---|---|
| Admin | `admin@fieldflow.demo` |
| Dispatcher | `dispatch@fieldflow.demo` |
| Technician | `tech@fieldflow.demo` |

Change or remove these before deploying anywhere public.

### Demo script (about 5 minutes)
1. Sign in as **Admin**, then **Customers → Add customer**.
2. Open the customer, then **New service request** (priority High).
3. On the request, **Convert to work order** (calls `sp_create_work_order`).
4. **Assign** a technician, then **Schedule a visit**. Try an overlapping time for the same technician to show the trigger rejecting it.
5. Sign out, sign in as **Technician**. The job appears under *My Jobs*. Click **Start job**.
6. Fill in **Complete this job** (calls `sp_complete_work_order`).
7. Back as Admin: the dashboard KPIs, activity feed and **Service History** reflect the job, and the work order's **Status history** shows each change and who made it.
8. **Reports** shows the explicit-cursor PL/SQL report.

## Testing

```bash
pip install -r requirements-dev.txt
pytest -q                                     # 28 tests: database + Flask, against real Oracle
# database-only suite, inside the container:
echo exit | docker exec -i -w /fieldflow/database fieldflow-oracle \
  bash -c 'sqlplus -s "$APP_USER/$APP_USER_PASSWORD@FREEPDB1" @09_db_tests.sql'
```

* `tests/test_database.py`: constraints, every trigger and procedure, savepoint rollback, cursor output, KPI view accuracy.
* `tests/test_app.py`: login/logout, CSRF, role permissions (including a technician opening someone else's job), validation, **the full 12-step business workflow end to end**, atomic lead conversion, and friendly display of FK errors.

Tests that write data tag their rows and delete them afterwards.

## Project structure

```
app/
  __init__.py        app factory, template filters, error handlers, security headers
  config.py          settings from environment variables
  db.py              Oracle pool, query helpers, @transactional, pagination
  errors.py          AppError types + ORA-xxxxx → user message translation
  security.py        login/role decorators, CSRF
  validation.py      server-side form validation
  services/          business logic (customers, leads, work_orders, appointments, reports, ...)
  blueprints/        routes (one per module)
  templates/         Jinja2 pages + reusable UI macros (partials/_ui.html)
  static/            CSS, JS, vendored Bootstrap / Bootstrap Icons / Chart.js (works offline)
database/            numbered Oracle scripts (see above)
tests/               pytest integration tests
scripts/             setup_db.sh, capture_screenshots.py, render_erd.py, build_report.py
docs/                ERD, screenshots, report, presentation outline
```

## Security notes
* Passwords hashed with scrypt (Werkzeug). No plain-text storage.
* Every SQL statement uses bind variables, never string-built user input.
* CSRF token on every POST. Session fixation is prevented on login. Redirect targets are restricted to local paths.
* Role checks on every route, plus record-level checks (technicians only see their own work orders).
* Security headers: CSP (`script-src 'self'`, no inline scripts), `X-Frame-Options`, `nosniff`.
* Credentials only come from environment variables, and `.env` is git-ignored.

## Known limitations
* This is a portfolio/academic project and has not been security-audited or load-tested for production. There's no login rate limiting, password reset email or account lockout yet.
* Single company (no multi-tenancy). Times use the database server's time zone.
* Integration tests need a running Oracle database. There's no mocked unit-test layer.

## Future improvements
Multi-company accounts · customer self-service portal · email/SMS notifications · invoicing and payments · technician mobile view with maps and route optimisation · file/photo attachments on jobs · AI-assisted request triage · hosted demo.

## Tech stack
Oracle AI Database 26ai Free (23.26) · SQL · PL/SQL · Python 3.13 · Flask 3.1 · python-oracledb 26.2 (Thin) · Jinja2 · Bootstrap 5.3 · Bootstrap Icons · Chart.js 4.4 · pytest · Docker

## License
[MIT](LICENSE)
