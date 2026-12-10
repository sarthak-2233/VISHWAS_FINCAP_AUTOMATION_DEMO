"""
Web automation for the CDAS pages (Selenium). Runs in continuation after the desktop login.

Flow:
  CDAS home -> Report Setup -> fill Module/Report ID (date is prefilled to today) ->
  OK -> tick BO checkbox -> Commit -> confirm 'Are you sure?' -> back to home.

INSTALL:  pip install selenium
"""
import os
import json
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from config import (CDAS_HOME_PATH, WEB_MODULE_ID, WEB_REPORT_ID,
                    REPORT_PARAMS_FILE, REPORT_DOWNLOAD_APP)

WEB_PAUSE = 2.0   # seconds between steps so you can watch (raise to slow it further)


def save_report_params(module_id, report_id):
    """Write the Module/Report ID so the Report Download desktop app shows the same values."""
    try:
        with open(REPORT_PARAMS_FILE, "w", encoding="utf-8") as f:
            json.dump({"module_id": module_id, "report_id": report_id}, f)
    except Exception as e:
        print(f"   (could not save report params: {e})")


def open_cdas_home():
    driver = webdriver.Chrome()          # Selenium 4 auto-manages the driver
    driver.maximize_window()
    driver.get(Path(CDAS_HOME_PATH).as_uri())
    print("   Web 1: CDAS home opened.")
    time.sleep(WEB_PAUSE)
    return driver


def open_report_setup(driver):
    """Click ONLY the 'Report Setup' tile (exact text — not 'Report Download'/'Reports')."""
    xpath = "//div[contains(@class,'tile')][.//div[normalize-space()='Report Setup']]"
    WebDriverWait(driver, 15).until(EC.element_to_be_clickable((By.XPATH, xpath))).click()
    WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.ID, "moduleId")))
    print("   Web 2: Report Setup opened.")
    time.sleep(WEB_PAUSE)


def fill_and_ok(driver, module_id, report_id):
    driver.find_element(By.ID, "moduleId").send_keys(module_id)
    time.sleep(WEB_PAUSE)
    driver.find_element(By.ID, "reportId").send_keys(report_id)
    time.sleep(WEB_PAUSE)
    # date field is prefilled to today and read-only
    driver.find_element(By.ID, "okBtn").click()
    WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.ID, "boChk")))
    save_report_params(module_id, report_id)   # carry these to the Report Download app
    print(f"   Web 3: filled Module '{module_id}' / Report '{report_id}', clicked OK.")
    time.sleep(WEB_PAUSE)


def tick_bo_and_commit(driver):
    driver.find_element(By.ID, "boChk").click()
    print("   Web 4: BO checkbox ticked.")
    time.sleep(WEB_PAUSE)

    driver.find_element(By.XPATH, "//button[normalize-space()='Commit']").click()
    print("   Web 5: clicked Commit.")

    # accept whatever dialogs appear (the 'Are you sure?' confirm, then the 'Committed' alert)
    for _ in range(3):
        try:
            WebDriverWait(driver, 5).until(EC.alert_is_present())
            alert = driver.switch_to.alert
            txt = alert.text
            alert.accept()
            print(f"      accepted dialog: {txt[:45]}")
            time.sleep(0.6)
        except Exception:
            break   # no more dialogs

    # best-effort: confirm we're back on the home grid (don't hard-fail if not)
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@class,'tile')]")))
        print("   Web 6: committed — back on CDAS home.")
    except Exception:
        print("   Web 6: committed (home grid not confirmed, continuing).")
    time.sleep(WEB_PAUSE)


def open_report_download(driver):
    """Click Report Download -> land on the 'Open this file?' page -> click Open."""
    main = driver.current_window_handle
    xpath = "//div[contains(@class,'tile')][.//div[normalize-space()='Report Download']]"
    WebDriverWait(driver, 15).until(EC.element_to_be_clickable((By.XPATH, xpath))).click()
    print("   Web 7: clicked 'Report Download'.")

    # a new tab opens with the 'Open this file?' prompt -> switch to it and let it be seen
    WebDriverWait(driver, 10).until(lambda d: len(d.window_handles) > 1)
    new_tab = [h for h in driver.window_handles if h != main][-1]
    driver.switch_to.window(new_tab)
    WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.ID, "openBtn")))
    print("   Web 8: landed on the 'Open this file?' page.")
    time.sleep(WEB_PAUSE)

    driver.find_element(By.ID, "openBtn").click()
    print("   Web 9: clicked 'Open' -> launching Report Download.")
    time.sleep(WEB_PAUSE)

    driver.switch_to.window(main)   # back to home; leave the 'Launching...' tab as-is


def download_report_desktop(module_id, report_id):
    """'Open' launched the ClickOnce app -> launch the mock desktop app and click Download."""
    import sys
    import subprocess
    from pywinauto import Application

    print(f"   Launching Report Download app: {REPORT_DOWNLOAD_APP}")
    if not os.path.exists(REPORT_DOWNLOAD_APP):
        print(f"   ❌ Not found: {REPORT_DOWNLOAD_APP}")
        print("      Set REPORT_DOWNLOAD_APP (via CDAS_HOME_PATH's folder) in config.py.")
        return

    proc = subprocess.Popen(
        [sys.executable, REPORT_DOWNLOAD_APP, "--module", module_id, "--report", report_id],
        stderr=subprocess.PIPE, text=True,
    )
    time.sleep(3)
    if proc.poll() is not None:          # it already exited => it crashed on launch
        err = (proc.stderr.read() or "").strip()
        print("   ❌ Report Download app crashed on launch:")
        print("      " + (err[-800:] if err else "(no error output)"))
        print("      Likely fix: this Python is missing PySide6 ->  uv pip install pyside6")
        return

    try:
        app = Application(backend="uia").connect(title="Report Download", timeout=20)
    except Exception as e:
        print(f"   ❌ Could not attach to the Report Download window: {e}")
        return

    dlg = app.window(title="Report Download")
    dlg.wait("visible ready", timeout=15)
    dlg.set_focus()
    time.sleep(WEB_PAUSE)
    print(f"   Desktop: Report Download opened (Module {module_id}, Report {report_id}).")

    # click Download (UIA invoke, fallback to click)
    btn = dlg.child_window(title="Download", control_type="Button")
    try:
        btn.invoke()
    except Exception:
        btn.click_input()
    print("   Desktop: clicked Download.")
    time.sleep(WEB_PAUSE)

    # dismiss the 'Download Complete' confirmation
    try:
        done = app.window(title="Download Complete")
        if done.exists(timeout=10):
            done.child_window(title="OK", control_type="Button").click_input()
            print("   Desktop: download confirmed.")
    except Exception:
        pass


def run(module_id=None, report_id=None, keep_open=True):
    """Full flow: Report Setup -> Report Download. Returns True on success."""
    module_id = module_id or WEB_MODULE_ID
    report_id = report_id or WEB_REPORT_ID

    driver = open_cdas_home()
    try:
        # --- Report Setup ---
        open_report_setup(driver)
        fill_and_ok(driver, module_id, report_id)
        tick_bo_and_commit(driver)
        print("✅ Report Setup completed.")

        # --- Report Download (same Module/Report ID) ---
        open_report_download(driver)
        download_report_desktop(module_id, report_id)
        print("✅ Report Download completed.")

        if keep_open:
            input("Press Enter to close the browser...")
        return True
    finally:
        if not keep_open:
            driver.quit()


if __name__ == "__main__":
    run()