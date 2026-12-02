# LinkedIn post (draft — post after you have pushed the repo and reviewed the wording)

I built FieldFlow, a CRM and field service management platform for small service businesses (IT support, HVAC, repair), as an Advanced Database Systems project with my team.

It covers the whole job lifecycle in one place: customer and lead management, service requests, work orders, technician assignment, a weekly dispatch board, service history and a live operations dashboard.

The part I'm proudest of is that the business rules live in the database, not only in the app:
• A PL/SQL state machine and trigger reject invalid work-order status changes
• Every status change is audited automatically, with the real app user recorded
• A compound trigger prevents double-booking a technician
• Stored procedures handle assignment and job completion with row locking and savepoint rollback
• An explicit-cursor PL/SQL report powers the technician performance page

It's tested with 36 PL/SQL tests and 28 integration tests, including the full request-to-completion workflow.

Stack: Oracle Database 23ai · SQL · PL/SQL · Python · Flask · Bootstrap · Chart.js

Code and screenshots: https://github.com/Jiyachaudharii/fieldflow-crm-fsm

#OracleDatabase #PLSQL #Python #Flask #DatabaseDesign #FullStackDevelopment #SoftwareEngineering
