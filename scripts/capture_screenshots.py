"""Capture real screenshots of the running app for the README and report.

Usage (app must be running on http://127.0.0.1:5050 with seed data):
    pip install playwright
    python scripts/capture_screenshots.py

Uses the locally installed Google Chrome (no browser download needed).
"""
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5050"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
PASSWORD = "FieldFlow2026!"


def login(page, email):
    page.goto(f"{BASE}/login")
    page.fill("#email", email)
    page.fill("#password", PASSWORD)
    page.click("button[type=submit]")
    page.wait_for_url(re.compile(r".*/dashboard"))


def shot(page, path, name, full_page=True, wait_charts=False):
    page.goto(f"{BASE}{path}")
    page.wait_for_load_state("networkidle")
    if wait_charts:
        page.wait_for_timeout(900)  # let Chart.js animations finish
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full_page)
    print("saved", name)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    page = ctx.new_page()

    page.goto(f"{BASE}/login")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=str(OUT / "01_login.png"))
    print("saved 01_login")

    login(page, "admin@fieldflow.demo")
    shot(page, "/dashboard", "02_dashboard", wait_charts=True)
    shot(page, "/customers/", "03_customers")
    shot(page, "/customers/1", "04_customer_detail")
    shot(page, "/leads/", "05_leads")
    shot(page, "/requests/", "06_service_requests")
    # a work order that is in progress, and one that is completed
    page.goto(f"{BASE}/work-orders/?status=IN_PROGRESS")
    first = page.locator("tr[data-href]").first.get_attribute("data-href")
    shot(page, first, "07_work_order_in_progress")
    shot(page, "/work-orders/1", "08_work_order_completed")
    shot(page, "/work-orders/", "09_work_orders")
    shot(page, "/appointments/", "10_schedule_board")
    shot(page, "/technicians/", "11_technicians")
    shot(page, "/history/", "12_service_history")
    shot(page, "/reports/", "13_reports_cursor", wait_charts=True)
    shot(page, "/users/", "14_users")

    tech = ctx.new_page()
    ctx.clear_cookies()
    login(tech, "tech@fieldflow.demo")
    shot(tech, "/dashboard", "15_technician_dashboard")

    mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True)
    m = mobile.new_page()
    login(m, "dispatch@fieldflow.demo")
    shot(m, "/dashboard", "16_mobile_dashboard", full_page=False, wait_charts=True)

    browser.close()
