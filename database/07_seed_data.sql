-- =====================================================================
-- FieldFlow | 07_seed_data.sql
-- Realistic DEMO data for a fictional company ("Northside Field
-- Services"). All people, businesses, emails (*.example) and phone
-- numbers (555-01xx) are fictional.
--
-- Work orders are NOT inserted directly: the script walks each job
-- through the real stored procedures and triggers (create -> assign
-- -> schedule -> start -> complete), then back-dates timestamps so
-- the dashboard has ~6 months of history. This also proves the
-- procedures and triggers work end to end.
--
-- Demo logins (password for all: FieldFlow2026!)
--   admin@fieldflow.demo      ADMIN
--   dispatch@fieldflow.demo   DISPATCHER
--   tech@fieldflow.demo       TECHNICIAN
-- =====================================================================
SET DEFINE OFF
SET SQLBLANKLINES ON
SET SERVEROUTPUT ON

-- ---------------------------------------------------------------------
-- Users (password hashes generated with werkzeug scrypt)
-- ---------------------------------------------------------------------
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Alex Morgan',  'admin@fieldflow.demo',      'scrypt:32768:8:1$vMlB9NAcHpNFRErq$3017562275c556e6b28078a9b60aa07efdcb8ad7cac437747a4f66b42c3fc872cf145e9e51b6a15f08b4bde8ab3636900e774f2362147513dfe71a2946900cfb', 'ADMIN');
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Priya Shah',   'dispatch@fieldflow.demo',   'scrypt:32768:8:1$VlZxVinG3R3n0uCF$187a8a307aeb521d70d66c5dc74e3e8d208300f70f5b4557cb0dd41244d57c14d205dd3825a103f09b52769148b137da4ec1fb7b7584e6b02feb59c3221ecc6c', 'DISPATCHER');
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Marcus Lee',   'marcus.lee@fieldflow.demo', 'scrypt:32768:8:1$HNkWtmTXulO0vNyP$be46d70328a999cf6a93458b339a8c408dc615677aa41fa50970959804a23bb11ddb15cdd46da073ca37a092e9714926f7a5c8f369ddac0d85cf6f8134137ef8', 'DISPATCHER');
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Daniel Ortiz', 'tech@fieldflow.demo',       'scrypt:32768:8:1$BvC4wVs6u9XOPqKJ$154af4ca1daec1c6005230c1734cb669cfaedf4ed5c3c55d5f694cfd377e04213546eedfd1f9cd6323217d73f3b83f867f8fc1e9730e5e03aacf726b6082b29d', 'TECHNICIAN');
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Aisha Khan',   'aisha.khan@fieldflow.demo', 'scrypt:32768:8:1$2kuzE0Gzo8Qm3Qlx$921f787c975e44c4333aa3126b857079a1daeeccee6e741789b23c16f7e2832e55f8616ffd1751dd3eca87a94be9053bf927866788fc24735b9116409d362c14', 'TECHNICIAN');
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Tom Becker',   'tom.becker@fieldflow.demo', 'scrypt:32768:8:1$59vCZfQhAbY7IVz5$33ac34b79c6606206c5541eff39c6a97cbe528214b93cb9882ca97034750f78ae3f47898d24f1fa0f519396869a91b52eba592dce05f5a9ca0b11473cc0f60df', 'TECHNICIAN');
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Grace Kim',    'grace.kim@fieldflow.demo',  'scrypt:32768:8:1$WJU3IDMX0Q0rNbA2$93a93bd908d4f2075f347f911ffbc762274417d53960dff2e1a6fc95ab46b6650fd9952d903337f849b1a16ac24671f1f6e1199dc3bcd6ebf319ecc0269ab813', 'TECHNICIAN');
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Luis Romero',  'luis.romero@fieldflow.demo','scrypt:32768:8:1$7lGvSkeGnsSYEcgx$e2b4c42bf3cb35403938f739805898995f4631ce4fb78bb7de6c9df2db831bfa299293849c4c5a03a1a75ac6b904797efeea65fd49c99410a18395280ddd412a', 'TECHNICIAN');
INSERT INTO users (full_name, email, password_hash, user_role) VALUES ('Nina Patel',   'nina.patel@fieldflow.demo', 'scrypt:32768:8:1$Ydsyzp9UVEUohSIy$c59f95cb531bb068580ac5d07187f67573dd4335f285fea0ebd7f9ce6f54145fd62a57e56b3b615aef7666c65e0db0621424fad90e8f9e2ce1ed2cdf759563f3', 'TECHNICIAN');

-- ---------------------------------------------------------------------
-- Technician profiles
-- ---------------------------------------------------------------------
INSERT INTO technicians (user_id, specialization, skill_level, hourly_rate, phone, hire_date)
SELECT user_id, 'Network Infrastructure', 'SENIOR', 85, '(201) 555-0141', DATE '2021-03-15' FROM users WHERE email = 'tech@fieldflow.demo';
INSERT INTO technicians (user_id, specialization, skill_level, hourly_rate, phone, hire_date)
SELECT user_id, 'Workstation and Hardware Repair', 'INTERMEDIATE', 65, '(201) 555-0142', DATE '2022-06-01' FROM users WHERE email = 'aisha.khan@fieldflow.demo';
INSERT INTO technicians (user_id, specialization, skill_level, hourly_rate, phone, hire_date)
SELECT user_id, 'HVAC and Environmental Controls', 'SENIOR', 90, '(201) 555-0143', DATE '2019-09-09' FROM users WHERE email = 'tom.becker@fieldflow.demo';
INSERT INTO technicians (user_id, specialization, skill_level, hourly_rate, phone, hire_date)
SELECT user_id, 'Security Systems (CCTV, Access)', 'INTERMEDIATE', 75, '(201) 555-0144', DATE '2023-01-16' FROM users WHERE email = 'grace.kim@fieldflow.demo';
INSERT INTO technicians (user_id, specialization, skill_level, hourly_rate, phone, hire_date)
SELECT user_id, 'Servers and Cloud', 'SENIOR', 95, '(201) 555-0145', DATE '2020-04-20' FROM users WHERE email = 'luis.romero@fieldflow.demo';
INSERT INTO technicians (user_id, specialization, skill_level, hourly_rate, phone, hire_date)
SELECT user_id, 'VoIP and Telecom', 'JUNIOR', 55, '(201) 555-0146', DATE '2024-08-05' FROM users WHERE email = 'nina.patel@fieldflow.demo';

-- ---------------------------------------------------------------------
-- Customers
-- ---------------------------------------------------------------------
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Riverside Dental Group', 'BUSINESS', 'Dr. Hannah Cole', 'office@riversidedental.example', '(201) 555-0101', '120 River St', 'Hackensack', 'NJ', '07601');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Maple Street Bakery', 'BUSINESS', 'Tony Russo', 'hello@maplestreetbakery.example', '(201) 555-0102', '45 Maple Ave', 'Teaneck', 'NJ', '07666');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Summit Law Partners', 'BUSINESS', 'Rachel Nunez', 'it@summitlaw.example', '(201) 555-0103', '300 Summit Ave', 'Hackensack', 'NJ', '07601');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Bergen Family Pediatrics', 'BUSINESS', 'Dr. Omar Haddad', 'admin@bergenpeds.example', '(201) 555-0104', '88 Prospect Ave', 'Hackensack', 'NJ', '07601');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Northgate Logistics', 'BUSINESS', 'Kevin Walsh', 'ops@northgatelogistics.example', '(201) 555-0105', '1500 Industrial Way', 'Carlstadt', 'NJ', '07072');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Palisade Fitness Club', 'BUSINESS', 'Jenna Morales', 'manager@palisadefitness.example', '(201) 555-0106', '210 Palisade Ave', 'Fort Lee', 'NJ', '07024');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Hudson Accounting LLC', 'BUSINESS', 'Samuel Park', 'office@hudsonaccounting.example', '(201) 555-0107', '77 Hudson St', 'Hoboken', 'NJ', '07030');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Greenway Veterinary Clinic', 'BUSINESS', 'Dr. Lisa Tran', 'frontdesk@greenwayvet.example', '(201) 555-0108', '34 Greenway Rd', 'Paramus', 'NJ', '07652');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Cedar Grove Realty', 'BUSINESS', 'Mark Bennett', 'team@cedargroverealty.example', '(973) 555-0109', '9 Pompton Ave', 'Cedar Grove', 'NJ', '07009');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Liberty Print Shop', 'BUSINESS', 'Ana Silva', 'print@libertyprint.example', '(201) 555-0110', '61 Main St', 'Hackensack', 'NJ', '07601');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Englewood Medical Imaging', 'BUSINESS', 'Dr. Raj Mehta', 'it@englewoodimaging.example', '(201) 555-0111', '400 Grand Ave', 'Englewood', 'NJ', '07631');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Ridgewood Montessori School', 'BUSINESS', 'Claire Dubois', 'office@ridgewoodmontessori.example', '(201) 555-0112', '15 Franklin Ave', 'Ridgewood', 'NJ', '07450');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Bluefin Seafood Restaurant', 'BUSINESS', 'Marco Bianchi', 'info@bluefinseafood.example', '(201) 555-0113', '500 River Rd', 'Edgewater', 'NJ', '07020');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Garden State Auto Repair', 'BUSINESS', 'Victor Ortega', 'service@gsautorepair.example', '(201) 555-0114', '1200 Route 4', 'Paramus', 'NJ', '07652');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Metro Coworking Hub', 'BUSINESS', 'Priyanka Rao', 'hello@metrocowork.example', '(201) 555-0115', '101 Hudson St', 'Jersey City', 'NJ', '07302');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Oakwood Community Center', 'BUSINESS', 'Denise Carter', 'office@oakwoodcc.example', '(201) 555-0116', '22 Oak St', 'Teaneck', 'NJ', '07666');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Sterling Insurance Agency', 'BUSINESS', 'Paul Novak', 'agency@sterlingins.example', '(201) 555-0117', '180 Essex St', 'Hackensack', 'NJ', '07601');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Fairview Senior Living', 'BUSINESS', 'Monica Reyes', 'facilities@fairviewsenior.example', '(201) 555-0118', '700 Anderson Ave', 'Fairview', 'NJ', '07022');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('James Whitaker', 'RESIDENTIAL', NULL, 'j.whitaker@mail.example', '(201) 555-0119', '14 Linden St', 'River Edge', 'NJ', '07661');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Sofia Alvarez', 'RESIDENTIAL', NULL, 's.alvarez@mail.example', '(201) 555-0120', '58 Elm Ct', 'Bergenfield', 'NJ', '07621');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Michael Chen', 'RESIDENTIAL', NULL, 'm.chen@mail.example', '(201) 555-0121', '3 Birch Ln', 'Paramus', 'NJ', '07652');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Emily Foster', 'RESIDENTIAL', NULL, 'e.foster@mail.example', '(201) 555-0122', '91 Spruce St', 'Maywood', 'NJ', '07607');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Harborview Hotel', 'BUSINESS', 'Steven Kwon', 'gm@harborviewhotel.example', '(201) 555-0123', '1 Harbor Blvd', 'Weehawken', 'NJ', '07086');
INSERT INTO customers (customer_name, customer_type, contact_name, email, phone, address_line, city, state_code, postal_code) VALUES ('Apex Engineering Group', 'BUSINESS', 'Laura Schmidt', 'it@apexeng.example', '(201) 555-0124', '250 Pehle Ave', 'Saddle Brook', 'NJ', '07663');

UPDATE customers
   SET created_by = (SELECT user_id FROM users WHERE email = 'admin@fieldflow.demo'),
       created_at = SYSTIMESTAMP - NUMTODSINTERVAL(200 + MOD(customer_id * 37, 220), 'DAY');

-- ---------------------------------------------------------------------
-- Leads (two already converted into customers)
-- ---------------------------------------------------------------------
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, customer_id, notes)
SELECT 'Steven Kwon', 'Harborview Hotel', 'gm@harborviewhotel.example', '(201) 555-0123', 'REFERRAL', 'CONVERTED', 12000,
       (SELECT user_id FROM users WHERE email = 'dispatch@fieldflow.demo'),
       (SELECT customer_id FROM customers WHERE email = 'gm@harborviewhotel.example'),
       'Referred by Riverside Dental. Signed annual support agreement.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, customer_id, notes)
SELECT 'Laura Schmidt', 'Apex Engineering Group', 'it@apexeng.example', '(201) 555-0124', 'WEBSITE', 'CONVERTED', 8500,
       (SELECT user_id FROM users WHERE email = 'marcus.lee@fieldflow.demo'),
       (SELECT customer_id FROM customers WHERE email = 'it@apexeng.example'),
       'Requested quote for network refresh via website form.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, notes)
SELECT 'Brian Doyle', 'Doyle Construction', 'bdoyle@doyleconstruction.example', '(201) 555-0131', 'PHONE', 'QUALIFIED', 6500,
       (SELECT user_id FROM users WHERE email = 'dispatch@fieldflow.demo'), 'Needs site-office networking for 3 job trailers.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, notes)
SELECT 'Fatima Noor', 'Sunrise Pharmacy', 'fnoor@sunrisepharmacy.example', '(201) 555-0132', 'WALK_IN', 'CONTACTED', 3200,
       (SELECT user_id FROM users WHERE email = 'marcus.lee@fieldflow.demo'), 'Interested in CCTV upgrade.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, notes)
SELECT 'Greg Hall', 'Hall Brothers Moving', 'greg@hallbrothers.example', NULL, 'EVENT', 'NEW', 4000,
       (SELECT user_id FROM users WHERE email = 'dispatch@fieldflow.demo'), 'Met at Bergen County small business expo.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, notes)
SELECT 'Yuki Tanaka', 'Tanaka Design Studio', 'yuki@tanakadesign.example', NULL, 'WEBSITE', 'NEW', 2500,
       NULL, 'Asked about managed backups for a 6-person studio.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, notes)
SELECT 'Robert King', 'Kingsway Car Wash', NULL, '(201) 555-0137', 'PHONE', 'LOST', 1800,
       (SELECT user_id FROM users WHERE email = 'marcus.lee@fieldflow.demo'), 'Chose a lower-cost provider.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, notes)
SELECT 'Nadia Petrova', 'Petrova Dance Academy', 'nadia@petrovadance.example', '(201) 555-0138', 'REFERRAL', 'QUALIFIED', 2200,
       (SELECT user_id FROM users WHERE email = 'dispatch@fieldflow.demo'), 'Sound system and Wi-Fi for two studios.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, notes)
SELECT 'Carlos Mendez', NULL, 'cmendez@mail.example', NULL, 'WEBSITE', 'CONTACTED', 600,
       (SELECT user_id FROM users WHERE email = 'marcus.lee@fieldflow.demo'), 'Home office setup.' FROM dual;
INSERT INTO leads (contact_name, company_name, email, phone, source, status, estimated_value, owner_user_id, notes)
SELECT 'Olivia Brooks', 'Brookside Daycare', 'obrooks@brooksidedaycare.example', '(201) 555-0140', 'EMAIL', 'NEW', 3500,
       NULL, 'Wants door access control for front entrance.' FROM dual;

-- ---------------------------------------------------------------------
-- Interactions, service requests and the full work-order lifecycle
-- ---------------------------------------------------------------------
DECLARE
  TYPE t_vc_list  IS TABLE OF VARCHAR2(2000);
  TYPE t_num_list IS TABLE OF NUMBER;
  TYPE t_id_map   IS TABLE OF NUMBER INDEX BY PLS_INTEGER;

  -- 18 job templates, 3 per technician (technician index = CEIL(template / 3))
  v_title t_vc_list := t_vc_list(
    'Office Wi-Fi drops every afternoon',
    'Network drops for three new desks',
    'Remote staff cannot connect to VPN',
    'Front desk PC will not boot',
    'Laptop screen replacement',
    'Quarterly printer maintenance',
    'Server closet overheating',
    'Thermostat schedules lost after outage',
    'Rooftop unit making grinding noise',
    'CCTV camera offline at loading dock',
    'Badge reader rejecting valid cards',
    'Install two rear parking lot cameras',
    'File server almost out of space',
    'Nightly backup job failing',
    'Migrate mailboxes to cloud email',
    'Desk phones losing dial tone',
    'Set up phone auto-attendant menu',
    'Conference room speakerphone echo');
  v_desc t_vc_list := t_vc_list(
    'Staff lose wireless connectivity between 2 and 4 PM. About 15 laptops are affected.',
    'Three new hires start Monday and need wired network drops at their desks.',
    'Remote employees have not been able to connect to the office VPN since Friday.',
    'Reception workstation shows a black screen after the logo. Patients cannot be checked in.',
    'Cracked display on a 14-inch staff laptop. Device otherwise works.',
    'Quarterly maintenance for four office printers. Frequent paper jams on the 2nd floor unit.',
    'Server closet reached 88 F this morning and the AC unit keeps cycling off.',
    'Six smart thermostats lost their schedules after last week''s power outage.',
    'Loud grinding noise coming from the rooftop HVAC unit above the main office.',
    'Loading dock camera shows NO SIGNAL on the recorder since the storm.',
    'Side entrance access reader intermittently denies valid employee badges.',
    'Add two cameras covering the rear parking lot after a recent break-in.',
    'The shared drive is at 97% capacity and users cannot save files.',
    'Backup job has failed three nights in a row with a timeout error.',
    'Move 12 mailboxes from the old on-premise server to the cloud email tenant.',
    'Several desk phones intermittently lose dial tone during business hours.',
    'Configure a phone menu that routes callers to sales, service and billing.',
    'Remote attendees hear a loud echo when calling into the main conference room.');
  v_summary t_vc_list := t_vc_list(
    'Replaced failing access point in conference room, moved two APs to non-overlapping channels and verified stable throughput for 30 minutes.',
    'Ran three Cat6 drops, terminated them at patch panel ports 14-16, labeled and certified each run.',
    'Renewed the expired VPN certificate on the firewall, updated client profiles for 8 users and confirmed remote access.',
    'Diagnosed a failed SSD, replaced the drive, restored the system image from backup and verified the check-in software.',
    'Replaced LCD panel and bezel, then tested display, webcam and hinge.',
    'Cleaned rollers and fusers on four printers, replaced the pickup roller on the 2nd floor unit and updated firmware.',
    'Replaced failed condenser fan motor, recharged refrigerant and confirmed the room holds 70 F under load.',
    'Reprogrammed six thermostats with business-hours schedules and enabled outage recovery mode.',
    'Replaced worn blower bearings and belt, lubricated the motor and verified airflow.',
    'Replaced damaged PoE cable and camera housing gasket. Camera is back online and recording.',
    'Updated reader firmware, re-synced the card database with the controller and tested 10 badges.',
    'Mounted and aimed two 4MP cameras, ran PoE lines and added them to the recorder with 30-day retention.',
    'Archived 1.2 TB of stale project files, expanded the volume and set quota alerts at 85%.',
    'Fixed expired service credentials and the network share timeout. Full backup completed successfully.',
    'Migrated 12 mailboxes, updated DNS records, enabled MFA and walked staff through webmail.',
    'Replaced a faulty PoE switch module, re-provisioned 9 handsets and confirmed call quality.',
    'Recorded greetings and built a three-option auto-attendant with after-hours routing.',
    'Relocated the speakerphone, enabled echo cancellation and recommended acoustic panels.');
  v_prio t_vc_list := t_vc_list(
    'HIGH', 'MEDIUM', 'CRITICAL', 'CRITICAL', 'LOW', 'LOW', 'CRITICAL', 'MEDIUM', 'HIGH',
    'HIGH', 'HIGH', 'MEDIUM', 'HIGH', 'CRITICAL', 'MEDIUM', 'HIGH', 'LOW', 'MEDIUM');
  v_est   t_num_list := t_num_list(240, 420, 300, 180, 220, 260, 650, 150, 520, 280, 310, 900, 380, 340, 1200, 260, 200, 190);
  v_hours t_num_list := t_num_list(2.5, 4, 2, 1.5, 1, 3, 4, 1, 3.5, 2, 2, 5, 3, 2.5, 6, 2, 1.5, 1.5);
  v_channel t_vc_list := t_vc_list('PHONE', 'EMAIL', 'WEB', 'PHONE', 'WALK_IN');

  v_tech_email t_vc_list := t_vc_list(
    'tech@fieldflow.demo', 'aisha.khan@fieldflow.demo', 'tom.becker@fieldflow.demo',
    'grace.kim@fieldflow.demo', 'luis.romero@fieldflow.demo', 'nina.patel@fieldflow.demo');

  -- Current (open) jobs: which template, and which state to leave it in
  v_active_tpl   t_num_list := t_num_list(1, 2, 3, 7, 10, 13, 16, 11, 8, 14, 5, 17, 9, 12);
  v_active_state t_vc_list  := t_vc_list('IN_PROGRESS', 'SCHEDULED', 'ASSIGNED', 'SCHEDULED',
                                         'IN_PROGRESS', 'SCHEDULED', 'ON_HOLD', 'ASSIGNED',
                                         'NEW', 'NEW', 'OPEN', 'OPEN', 'OPEN', 'CANCELLED');

  v_itype   t_vc_list := t_vc_list('CALL', 'EMAIL', 'MEETING', 'SITE_VISIT', 'NOTE');
  v_isubj   t_vc_list := t_vc_list('Quarterly check-in call', 'Sent service agreement renewal',
                                   'Reviewed upcoming equipment upgrades', 'Walkthrough of network closet',
                                   'Customer prefers morning appointments');

  v_tech  t_id_map;
  v_cust  t_id_map;
  l_disp1 NUMBER;
  l_disp2 NUMBER;
  l_req   NUMBER;
  l_wo    NUMBER;
  l_appt  NUMBER;
  l_hist  NUMBER;
  l_tpl   PLS_INTEGER;
  l_ti    PLS_INTEGER;
  l_days  NUMBER;
  l_created DATE;
  l_start   DATE;
  l_end     DATE;
  l_state   VARCHAR2(20);
  l_rating  NUMBER;

  PROCEDURE act_as (p_email IN VARCHAR2) IS
  BEGIN
    -- Same mechanism the Flask app uses, so STATUS_AUDIT.changed_by is realistic
    DBMS_SESSION.SET_IDENTIFIER(p_email);
  END act_as;

  FUNCTION new_request (p_tpl IN PLS_INTEGER, p_cust IN NUMBER, p_created IN DATE, p_by IN NUMBER) RETURN NUMBER IS
    l_id NUMBER;
  BEGIN
    INSERT INTO service_requests (customer_id, title, description, priority, channel, created_by, created_at)
    VALUES (p_cust, v_title(p_tpl), v_desc(p_tpl), v_prio(p_tpl), v_channel(MOD(p_tpl, 5) + 1), p_by, p_created)
    RETURNING request_id INTO l_id;
    RETURN l_id;
  END new_request;

  PROCEDURE spread_audit (p_wo IN NUMBER, p_from IN DATE) IS
  BEGIN
    UPDATE status_audit sa
       SET changed_at = p_from + (1 + 0.5 * (SELECT COUNT(*) FROM status_audit x
                                             WHERE x.work_order_id = sa.work_order_id
                                               AND x.audit_id < sa.audit_id)) / 24
     WHERE work_order_id = p_wo;
  END spread_audit;
BEGIN
  SELECT user_id INTO l_disp1 FROM users WHERE email = 'dispatch@fieldflow.demo';
  SELECT user_id INTO l_disp2 FROM users WHERE email = 'marcus.lee@fieldflow.demo';

  FOR i IN 1 .. v_tech_email.COUNT LOOP
    SELECT t.technician_id INTO v_tech(i)
      FROM technicians t JOIN users u ON u.user_id = t.user_id
     WHERE u.email = v_tech_email(i);
  END LOOP;

  FOR r IN (SELECT customer_id, ROWNUM AS rn
              FROM (SELECT customer_id FROM customers ORDER BY customer_id)) LOOP
    v_cust(r.rn) := r.customer_id;
  END LOOP;

  -- Interactions: 1-3 per customer over the last ~6 months
  FOR c IN 1 .. v_cust.COUNT LOOP
    FOR k IN 1 .. 1 + MOD(c, 3) LOOP
      INSERT INTO interactions (customer_id, user_id, interaction_type, subject, notes, interaction_at, created_at)
      VALUES (v_cust(c),
              CASE MOD(c + k, 2) WHEN 0 THEN l_disp1 ELSE l_disp2 END,
              v_itype(MOD(c + k, 5) + 1),
              v_isubj(MOD(c + k, 5) + 1),
              'Logged by account manager.',
              SYSTIMESTAMP - NUMTODSINTERVAL(MOD(c * 13 + k * 29, 170) + 1, 'DAY'),
              SYSTIMESTAMP - NUMTODSINTERVAL(MOD(c * 13 + k * 29, 170) + 1, 'DAY'));
    END LOOP;
  END LOOP;

  -- Part 1: 30 completed jobs spread over the last ~6 months
  FOR i IN 1 .. 30 LOOP
    l_tpl     := MOD(i - 1, 18) + 1;
    l_ti      := CEIL(l_tpl / 3);
    l_days    := 180 - ROUND((i - 1) * 6.14);
    l_created := TRUNC(SYSDATE) - l_days + (8 + MOD(i, 3)) / 24;
    l_start   := TRUNC(SYSDATE) - l_days + 1 + (9 + MOD(i, 4) * 2) / 24;
    l_end     := l_start + v_hours(l_tpl) / 24;
    l_rating  := CASE WHEN MOD(i, 5) = 3 THEN NULL
                      WHEN MOD(i, 7) = 0 THEN 3
                      WHEN MOD(i, 3) = 1 THEN 4
                      ELSE 5 END;

    act_as(CASE MOD(i, 2) WHEN 0 THEN 'dispatch@fieldflow.demo' ELSE 'marcus.lee@fieldflow.demo' END);
    l_req := new_request(l_tpl, v_cust(MOD(i * 7, v_cust.COUNT) + 1), l_created,
                         CASE MOD(i, 2) WHEN 0 THEN l_disp1 ELSE l_disp2 END);
    sp_create_work_order(l_req, v_est(l_tpl), l_disp1, l_wo);
    sp_assign_technician(l_wo, v_tech(l_ti));
    sp_schedule_appointment(l_wo, l_start, l_end, NULL, l_disp1, l_appt);

    act_as(v_tech_email(l_ti));
    UPDATE work_orders SET status = 'IN_PROGRESS' WHERE work_order_id = l_wo;
    sp_complete_work_order(l_wo, v_summary(l_tpl),
                           ROUND(v_est(l_tpl) * (0.9 + MOD(i, 4) * 0.08)),
                           v_hours(l_tpl), l_rating, l_hist);

    -- Back-date to the simulated timeline (status is untouched, so no new audit rows)
    UPDATE service_requests SET created_at = l_created, resolved_at = l_end WHERE request_id = l_req;
    UPDATE work_orders
       SET created_at = l_created + 1 / 24, assigned_at = l_created + 2 / 24, completed_at = l_end
     WHERE work_order_id = l_wo;
    UPDATE appointments SET created_at = l_created + 2 / 24 WHERE appointment_id = l_appt;
    UPDATE service_history SET completed_at = l_end, created_at = l_end WHERE history_id = l_hist;
    UPDATE status_audit
       SET changed_at = CASE new_status
                          WHEN 'NEW'         THEN l_created + 1 / 24
                          WHEN 'ASSIGNED'    THEN l_created + 2 / 24
                          WHEN 'SCHEDULED'   THEN l_created + 2.25 / 24
                          WHEN 'IN_PROGRESS' THEN l_start
                          ELSE l_end
                        END
     WHERE work_order_id = l_wo;
  END LOOP;

  -- Part 2: current jobs in every stage of the lifecycle
  FOR k IN 1 .. v_active_tpl.COUNT LOOP
    l_tpl     := v_active_tpl(k);
    l_ti      := CEIL(l_tpl / 3);
    l_state   := v_active_state(k);
    l_created := SYSDATE - (v_active_tpl.COUNT - k + 1) * 0.8;

    act_as('dispatch@fieldflow.demo');
    l_req := new_request(l_tpl, v_cust(MOD(k * 5 + 3, v_cust.COUNT) + 1), l_created, l_disp1);

    IF l_state = 'CANCELLED' THEN
      UPDATE service_requests SET status = 'CANCELLED' WHERE request_id = l_req;
    ELSIF l_state <> 'OPEN' THEN
      sp_create_work_order(l_req, v_est(l_tpl), l_disp1, l_wo);

      IF l_state IN ('ASSIGNED', 'SCHEDULED', 'IN_PROGRESS', 'ON_HOLD') THEN
        sp_assign_technician(l_wo, v_tech(l_ti));

        IF l_state IN ('SCHEDULED', 'IN_PROGRESS', 'ON_HOLD') THEN
          l_start := CASE l_state
                       WHEN 'SCHEDULED'   THEN TRUNC(SYSDATE) + 1 + MOD(k, 3) + (9 + MOD(k, 4)) / 24
                       WHEN 'IN_PROGRESS' THEN SYSDATE - 1 / 24
                       ELSE TRUNC(SYSDATE) - 2 + 10 / 24
                     END;
          l_end := l_start + v_hours(l_tpl) / 24;
          sp_schedule_appointment(l_wo, l_start, l_end, 'Customer confirmed by phone.', l_disp1, l_appt);

          IF l_state IN ('IN_PROGRESS', 'ON_HOLD') THEN
            act_as(v_tech_email(l_ti));
            UPDATE work_orders SET status = 'IN_PROGRESS' WHERE work_order_id = l_wo;
            IF l_state = 'ON_HOLD' THEN
              UPDATE work_orders SET status = 'ON_HOLD' WHERE work_order_id = l_wo;
              UPDATE appointments
                 SET status = 'COMPLETED', notes = 'Visit done; waiting on a replacement part.'
               WHERE appointment_id = l_appt;
            END IF;
          END IF;
        END IF;
      END IF;

      UPDATE work_orders SET created_at = l_created + 1 / 24 WHERE work_order_id = l_wo;
      spread_audit(l_wo, l_created);
      -- Work starts when the visit starts; keep audit and assigned_at consistent
      IF l_state IN ('IN_PROGRESS', 'ON_HOLD') THEN
        UPDATE status_audit SET changed_at = l_start
         WHERE work_order_id = l_wo AND new_status = 'IN_PROGRESS';
        UPDATE status_audit SET changed_at = l_end
         WHERE work_order_id = l_wo AND new_status = 'ON_HOLD';
      END IF;
      UPDATE work_orders wo
         SET assigned_at = (SELECT MAX(changed_at) FROM status_audit sa
                             WHERE sa.work_order_id = wo.work_order_id AND sa.new_status = 'ASSIGNED')
       WHERE work_order_id = l_wo AND technician_id IS NOT NULL;
    END IF;
  END LOOP;

  -- Technician roster status
  UPDATE technicians SET availability = 'ON_LEAVE' WHERE technician_id = v_tech(2);
  UPDATE technicians SET availability = 'BUSY'     WHERE technician_id = v_tech(4);

  DBMS_SESSION.CLEAR_IDENTIFIER;
  DBMS_OUTPUT.PUT_LINE('Seed complete.');
END;
/

COMMIT;
