"""Build the academic project report: docs/FieldFlow_Project_Report.docx

Format: Times New Roman 12 pt, single line spacing, 1-inch margins.
Body (sections 1-9) is written to fit in five pages; front page and appendix
are excluded from that limit. The appendix contains every SQL, PL/SQL,
Python and front-end source file, read straight from the repository.

Usage:  python scripts/build_report.py
Replace the [bracketed placeholders] on the front page before submitting.
"""
from pathlib import Path

from docx import Document
from PIL import Image
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "docs" / "FieldFlow_Project_Report.docx"
FONT = "Times New Roman"
MONO = "Courier New"

doc = Document()

# ------------------------------------------------------------------ styles
def set_font(style_or_run, name=FONT, size=12, bold=None, color=None):
    font = style_or_run.font
    font.name = name
    font.size = Pt(size)
    if bold is not None:
        font.bold = bold
    if color is not None:
        font.color.rgb = color
    rpr = style_or_run.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


normal = doc.styles["Normal"]
set_font(normal)
normal.paragraph_format.line_spacing = 1.0
normal.paragraph_format.space_after = Pt(4)
normal.paragraph_format.space_before = Pt(0)
for level in (1, 2):
    h = doc.styles[f"Heading {level}"]
    set_font(h, size=12, bold=True, color=RGBColor(0, 0, 0))
    h.font.italic = False
    h.paragraph_format.space_before = Pt(8 if level == 1 else 4)
    h.paragraph_format.space_after = Pt(2)
    h.paragraph_format.keep_with_next = True
for name in ("List Bullet", "Caption"):
    set_font(doc.styles[name], size=12)
doc.styles["Caption"].font.italic = True
doc.styles["Caption"].font.color.rgb = RGBColor(0, 0, 0)

section = doc.sections[0]
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(section, side, Inches(1))
section.page_width, section.page_height = Inches(8.5), Inches(11)


def add_page_number_footer(sec):
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)
    set_font(run)


# ----------------------------------------------------------------- helpers
def para(text="", bold_lead=None, align=None, size=12, space_after=None, italic=False):
    p = doc.add_paragraph()
    if bold_lead:
        r = p.add_run(bold_lead)
        r.bold = True
        set_font(r, size=size)
    r = p.add_run(text)
    r.italic = italic
    set_font(r, size=size)
    if align:
        p.alignment = align
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    return p


def bullets(items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(1)
        if isinstance(item, tuple):
            r = p.add_run(item[0])
            r.bold = True
            set_font(r)
            r = p.add_run(item[1])
        else:
            r = p.add_run(item)
        set_font(r)


def table(rows, widths, header=True, size=11):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = t.cell(i, j)
            cell.width = Inches(widths[j])
            cell.paragraphs[0].paragraph_format.space_after = Pt(0)
            run = cell.paragraphs[0].add_run(str(value))
            set_font(run, size=size, bold=(header and i == 0))
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


def figure(path, width, caption):
    doc.add_picture(str(path), width=Inches(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.paragraphs[-1].paragraph_format.space_after = Pt(0)
    c = doc.add_paragraph(caption, style="Caption")
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER


def code_block(text, size=8):
    for line in text.rstrip("\n").split("\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(line.replace("\t", "    ") or " ")
        set_font(r, name=MONO, size=size)


def cropped(path, ratio=1.6):
    """Top 'first screen' of a full-page screenshot, to keep body figures compact."""
    img = Image.open(path)
    w, h = img.size
    target = int(w / ratio)
    if h <= target:
        return path
    out = ROOT / "docs" / "screenshots" / ".report_crops" / path.name
    out.parent.mkdir(exist_ok=True)
    img.crop((0, 0, w, target)).save(out)
    return out


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ============================================================== FRONT PAGE
for _ in range(6):
    para("")
para("FieldFlow", align=WD_ALIGN_PARAGRAPH.CENTER, size=20).runs[0].bold = True
para("An Integrated Customer Relationship Management and Field Service Management Platform "
     "Built on Oracle Database, PL/SQL and Python Flask", align=WD_ALIGN_PARAGRAPH.CENTER, size=14)
para("")
para("Advanced Database Systems: Group Project Report", align=WD_ALIGN_PARAGRAPH.CENTER)
para("")
for line in ("[Team member 1 name]", "[Team member 2 name]", "[Team member 3 name]", "",
             "[Course code and section]", "[Instructor name]", "[University name]", "December 2026"):
    para(line, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
para("")
para("Source code: https://github.com/Jiyachaudharii/fieldflow-crm-fsm", align=WD_ALIGN_PARAGRAPH.CENTER, size=11)

# Body in its own section so page numbering starts at 1
body = doc.add_section(WD_SECTION.NEW_PAGE)
body.footer.is_linked_to_previous = False
pg = OxmlElement("w:pgNumType")
pg.set(qn("w:start"), "1")
body._sectPr.append(pg)
add_page_number_footer(body)

# ================================================================== BODY
doc.add_heading("1. Problem Statement", level=1)
para("Small service companies (IT support firms, HVAC and plumbing contractors, equipment repair shops) "
     "with roughly 10 to 20 technicians typically manage customers in spreadsheets, receive service "
     "requests by email or phone, dispatch technicians by phone, book visits in a shared calendar and "
     "record finished work on paper. Because these records are disconnected, the business double-books "
     "technicians, loses track of who changed a job and when, cannot see workload or revenue without "
     "manual consolidation, and has no reliable history of the work done for each customer.")
para("FieldFlow is a database-driven web application that brings this entire workflow into a single "
     "Oracle database: customer and lead management, service requests, work orders, technician "
     "assignment, scheduling, service history and operational analytics. A design goal was that the "
     "core business rules are enforced by the database itself (constraints, triggers and stored "
     "procedures), so they hold regardless of which client accesses the data.")

doc.add_heading("2. Hardware and Software Versions", level=1)
table([
    ["Component", "Version used"],
    ["Hardware", "Apple MacBook, Apple M4 (arm64), 16 GB RAM"],
    ["Operating system", "macOS 26.7.3"],
    ["Database", "Oracle AI Database 26ai Free, Release 23.26.4.0.0 (Docker image gvenzl/oracle-free:23-slim)"],
    ["Database tools", "SQL*Plus 23.26.4; Oracle SQL Developer (optional GUI); Docker 29.9.2"],
    ["Backend", "Python 3.13.9, Flask 3.1.3, Werkzeug 3.1.9, Jinja2 3.1.6, python-oracledb 26.2.0 (Thin mode)"],
    ["Frontend", "HTML5, CSS3, Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Chart.js 4.4.4, JavaScript (ES2015+)"],
    ["Testing", "pytest 9.2.0; PL/SQL test script (09_db_tests.sql); Playwright 1.65.3 for screenshots"],
    ["Version control", "Git 2.50.1, GitHub"],
], [1.6, 4.9])

doc.add_heading("3. Database Requirements", level=1)
para("The system has three roles: Admin (full access), Dispatcher (CRM and operations) and Technician "
     "(only their own jobs). The following business rules drove the design; the right-hand column shows "
     "where each is enforced in Oracle.")
table([
    ["Business rule", "Oracle enforcement"],
    ["A customer can submit many service requests", "FK service_requests.customer_id (1:N)"],
    ["A request generates work orders, but only one active order at a time",
     "Function-based unique index ux_wo_active_request"],
    ["A technician has many work orders; appointments cannot overlap", "Compound trigger trg_appointments_no_overlap"],
    ["Work orders follow valid status transitions", "fn_wo_transition_allowed + trigger trg_wo_validate"],
    ["Every status change is audited", "Trigger trg_wo_status_audit writes STATUS_AUDIT"],
    ["Completed work creates a service-history record", "sp_complete_work_order; trigger blocks completion without it"],
    ["Only available, active technicians receive work", "sp_assign_technician validation"],
    ["Data validity (priorities, statuses, ratings 1-5, costs >= 0, unique emails)", "30 CHECK, 4 UNIQUE, NOT NULL constraints"],
    ["Dashboard metrics come from live data", "Views v_dashboard_kpis, v_monthly_revenue, v_technician_workload"],
], [3.5, 3.0])

doc.add_heading("4. Entity-Relationship Diagram (Crow's Foot)", level=1)
para("The normalized schema has ten tables linked by seventeen foreign keys. USERS holds every login; "
     "TECHNICIANS is a 1:1 profile extension of a user. A CUSTOMER submits SERVICE_REQUESTS; each request "
     "generates WORK_ORDERS, which have APPOINTMENTS, at most one SERVICE_HISTORY record and many "
     "STATUS_AUDIT rows. LEADS optionally reference the CUSTOMER they were converted into, and "
     "INTERACTIONS record contact with a customer by a user.")
figure(ROOT / "docs" / "ERD.png", 4.7, "Figure 1. FieldFlow ERD in Crow's Foot notation (generated from docs/erd.mmd).")

doc.add_heading("5. Oracle SQL and PL/SQL Implementation", level=1)
para("Schema. ", bold_lead=None)
doc.paragraphs[-1].runs[0].bold = True
doc.paragraphs[-1].add_run(
    "Scripts 01-03 create the tables with identity primary keys, NOT NULL, UNIQUE, CHECK and default "
    "constraints; seventeen foreign keys with deliberate ON DELETE behaviour (restrict for business "
    "records, cascade for interactions, set null for creator columns); twenty-one indexes, including "
    "indexes on every foreign key and a function-based index on UPPER(customer_name) for search; and six "
    "views that use INNER and LEFT joins, GROUP BY aggregates, conditional COUNT(CASE ...) expressions "
    "and scalar subqueries.").font.name = FONT
para("Explicit cursor. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run(
    "sp_technician_performance_report declares a parameterised explicit cursor (date range) over "
    "technicians LEFT JOIN work orders. It uses OPEN, a FETCH loop exiting on %NOTFOUND, %ROWCOUNT for "
    "the total line, and %ISOPEN in the exception handler, and prints total, completed and pending jobs, "
    "completion percentage and revenue per technician. The Flask Reports page calls the same procedure "
    "and reads its DBMS_OUTPUT, so the report shown in the UI is the actual cursor output.")
para("Triggers. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run(
    "trg_wo_status_audit (AFTER INSERT OR UPDATE OF status) records every status change in STATUS_AUDIT, "
    "including the application user, which Flask passes through the session's CLIENT_IDENTIFIER. "
    "trg_wo_sync_request keeps the parent service request in step (IN_PROGRESS, RESOLVED, or back to "
    "OPEN on cancellation). trg_wo_validate rejects illegal transitions (ORA-20004) and any attempt to "
    "mark a job COMPLETED without a service-history record (ORA-20010). trg_appointments_no_overlap is a "
    "compound trigger: a row-level trigger cannot query the table it is modifying (ORA-04091), so it "
    "collects changed rows and checks overlaps after the statement, on both INSERT and UPDATE.")
para("Stored procedures. ", bold_lead=None).runs[0].bold = True
doc.paragraphs[-1].add_run(
    "sp_assign_technician and sp_complete_work_order are the two required procedures; "
    "sp_create_work_order, sp_schedule_appointment and sp_cancel_appointment complete the workflow. Each "
    "takes typed IN/OUT parameters, locks the rows it changes with SELECT ... FOR UPDATE (scheduling also "
    "locks the technician row to serialise concurrent bookings), validates state, raises meaningful "
    "RAISE_APPLICATION_ERROR codes (-20001 to -20012), and sets a SAVEPOINT that it rolls back to on any "
    "error. Procedures never COMMIT; the caller owns the transaction. The seed script itself drives all "
    "40 demo work orders through these procedures, which exercised them end to end.")
code_block(
    "CREATE UNIQUE INDEX ux_wo_active_request\n"
    "  ON work_orders (CASE WHEN status <> 'CANCELLED' THEN request_id END);\n"
    "-- in sp_complete_work_order: history first, then status (trigger requires it)\n"
    "INSERT INTO service_history (...) VALUES (...) RETURNING history_id INTO p_history_id;\n"
    "UPDATE work_orders SET status = 'COMPLETED', ... WHERE work_order_id = p_work_order_id;", size=9)

doc.add_heading("6. Frontend Implementation", level=1)
para("The web application uses Flask with a layered structure: blueprints (routes and role checks), "
     "services (business logic and validation) and a database module (connection pool, bind-variable "
     "helpers, a @transactional decorator that commits or rolls back, and translation of ORA- errors into "
     "user-friendly messages). The interface is built with Jinja2 templates, Bootstrap 5 and a custom "
     "design system (sidebar navigation, KPI cards, data tables with search, filters and pagination, "
     "status badges, form validation, empty states and a responsive mobile layout). Chart.js renders "
     "revenue, status and workload charts from JSON produced by Oracle queries. There are fourteen "
     "modules/pages, including a weekly dispatch board. Security measures include scrypt password "
     "hashing, CSRF tokens, role- and record-level authorization, bind variables only, and a Content "
     "Security Policy.")

doc.add_heading("7. Screenshots", level=1)
shots = doc.add_table(rows=2, cols=2)
for i, (fname, cap) in enumerate([
        ("02_dashboard.png", "Figure 2. Dashboard (live Oracle KPIs)"),
        ("07_work_order_in_progress.png", "Figure 3. Work order with audit trail"),
        ("10_schedule_board.png", "Figure 4. Dispatch board"),
        ("13_reports_cursor.png", "Figure 5. Explicit-cursor report in the UI")]):
    cell = shots.cell(i // 2, i % 2)
    run = cell.paragraphs[0].add_run()
    run.add_picture(str(cropped(SHOTS / fname)), width=Inches(3.05))
    cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap_p = cell.add_paragraph(cap)
    cap_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(cap_p.runs[0], size=11)
    cap_p.runs[0].italic = True
para("Additional screenshots are in Appendix A.", size=12)

doc.add_heading("8. Results and Discussion", level=1)
para("All database objects compiled with no invalid objects. The PL/SQL test script 09_db_tests.sql "
     "ran 36 assertions against Oracle covering every constraint type, trigger and procedure, on both "
     "valid and invalid paths. All 36 passed, and all changes were rolled back. A pytest suite of 28 "
     "integration tests against the same database also passed. It covers login/logout, CSRF, role "
     "permissions (including a technician attempting to open another technician's job), form "
     "validation, atomic lead conversion and the complete 12-step business workflow: create customer, "
     "log request, convert to work order, assign, schedule (with an overlapping booking correctly "
     "rejected), technician starts and completes the job, and the audit trail, service history and "
     "dashboard reflect the change.")
para("The main lesson was the value of putting business rules in the database. Because transitions, "
     "auditing and overlap checks live in triggers, a direct UPDATE from SQL Developer is held to the "
     "same rules as the web application. Using CLIENT_IDENTIFIER lets the audit trail name the real "
     "application user even though the application connects through one pooled database account. "
     "The compound trigger avoided the mutating-table error that a naive overlap trigger produces. "
     "Limitations: the application is a single-company system, it has not been load-tested or "
     "security-audited for production, and the figures in the screenshots come from fictional "
     "seed data. Planned extensions include multi-tenancy, invoicing, notifications, a customer "
     "portal and a hosted demo.")

doc.add_heading("9. References", level=1)
refs = [
    "Coronel, C., & Morris, S. (2019). Database systems: Design, implementation, and management (13th ed.). Cengage Learning.",
    "Elmasri, R., & Navathe, S. B. (2016). Fundamentals of database systems (7th ed.). Pearson.",
    "Oracle. (n.d.). Oracle Database PL/SQL language reference, 23ai. Retrieved December 2, 2026, from https://docs.oracle.com/en/database/oracle/oracle-database/23/lnpls/",
    "Oracle. (n.d.). python-oracledb documentation. Retrieved December 2, 2026, from https://python-oracledb.readthedocs.io/",
    "OWASP Foundation. (2021). OWASP Top 10: 2021. https://owasp.org/Top10/",
    "Pallets Projects. (n.d.). Flask documentation (3.1.x). Retrieved December 2, 2026, from https://flask.palletsprojects.com/",
]
for ref in refs:
    p = para(ref, size=12, space_after=2)
    p.paragraph_format.left_indent = Inches(0.5)
    p.paragraph_format.first_line_indent = Inches(-0.5)

# =============================================================== APPENDIX
appendix = doc.add_section(WD_SECTION.NEW_PAGE)
appendix.footer.is_linked_to_previous = True
doc.add_heading("Appendix A. Additional Screenshots", level=1)
for fname, cap in [
        ("01_login.png", "Sign-in page with demo accounts"),
        ("03_customers.png", "Customer list with search and filters"),
        ("04_customer_detail.png", "Customer profile: requests, service history, interactions"),
        ("05_leads.png", "Leads pipeline"),
        ("06_service_requests.png", "Service requests"),
        ("08_work_order_completed.png", "Completed work order with service record"),
        ("09_work_orders.png", "Work order list"),
        ("11_technicians.png", "Technicians and workload"),
        ("12_service_history.png", "Service history"),
        ("14_users.png", "User management (Admin)"),
        ("15_technician_dashboard.png", "Technician view"),
        ("16_mobile_dashboard.png", "Mobile layout")]:
    figure(SHOTS / fname, 2.6 if fname.startswith("16") else 6.0, cap)

SECTIONS = [
    ("Appendix B. SQL and PL/SQL Source", sorted((ROOT / "database").glob("*.sql"))),
    ("Appendix C. Python Backend Source",
     [ROOT / "run.py"] + sorted((ROOT / "app").glob("*.py")) + sorted((ROOT / "app" / "services").glob("*.py"))
     + sorted((ROOT / "app" / "blueprints").glob("*.py"))),
    ("Appendix D. Frontend Source (templates, CSS, JavaScript)",
     sorted((ROOT / "app" / "templates").rglob("*.html")) + [ROOT / "app/static/css/app.css",
                                                             ROOT / "app/static/js/app.js",
                                                             ROOT / "app/static/js/charts.js"]),
    ("Appendix E. Automated Tests", sorted((ROOT / "tests").glob("*.py"))),
]
for title, files in SECTIONS:
    page_break()
    doc.add_heading(title, level=1)
    for f in files:
        if f.name == "__init__.py" and f.stat().st_size < 120:
            continue
        doc.add_heading(str(f.relative_to(ROOT)), level=2)
        code_block(f.read_text())

doc.save(OUT)
print(f"saved {OUT.relative_to(ROOT)}")
