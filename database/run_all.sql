-- =====================================================================
-- FieldFlow | run_all.sql
-- Builds the whole database from scratch (drops FieldFlow objects only).
--   SQL*Plus / SQLcl:  @run_all.sql   (run from the database/ folder)
--   SQL Developer:     open each numbered script in order, press F5
-- =====================================================================
SET ECHO OFF
SET FEEDBACK ON
SET SERVEROUTPUT ON SIZE UNLIMITED
SET DEFINE OFF
SET SQLBLANKLINES ON
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK

PROMPT === 00 Drop existing FieldFlow objects
@@00_drop_all.sql
PROMPT === 01 Tables
@@01_schema.sql
PROMPT === 02 Foreign keys and indexes
@@02_constraints_indexes.sql
PROMPT === 03 Views
@@03_views.sql
PROMPT === 04 Triggers
@@04_triggers.sql
PROMPT === 05 Stored procedures
@@05_procedures.sql
PROMPT === 06 Explicit cursor report
@@06_cursor_report.sql

PROMPT === Compilation check (should list no rows)
SELECT object_type, object_name, status FROM user_objects WHERE status <> 'VALID';

PROMPT === 07 Seed data
@@07_seed_data.sql
PROMPT === 09 Database tests
@@09_db_tests.sql
PROMPT === Done
