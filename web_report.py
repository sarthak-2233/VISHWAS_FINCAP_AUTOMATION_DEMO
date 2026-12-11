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
from datetime import datetime

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from config import (CDAS_HOME_PATH, WEB_MODULE_ID, WEB_REPORT_ID,
                    REPORT_PARAMS_FILE, REPORT_DOWNLOAD_APP, REPORTS)
from dialogs import handle_dialog   # auto-handles popups by text -> button

WEB_PAUSE = 2.0   # seconds between steps so you can watch (raise to slow it further)

# proof files land here so you can see each step worked
OUTPUT_DIR = Path(__file__).resolve().parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def report_folder(module_id, report_id):
    """A separate folder per report type: output/<module>_<report>/"""
    d = OUTPUT_DIR / f"{module_id}_{report_id}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_setup_success(module_id, report_id):
    """Small confirmation file written (in this report's folder) when Report Setup commits."""
    d = report_folder(module_id, report_id)
    f = d / "setup_success.txt"
    f.write_text(
        f"REPORT SETUP SUCCESS\nModule ID: {module_id}\nReport ID: {report_id}\n"
        f"Time: {datetime.now():%Y-%m-%d %H:%M:%S}\n", encoding="utf-8")
    print(f"   📄 setup confirmation: output/{module_id}_{report_id}/{f.name}")


def write_download_file(module_id, report_id):
    """The 'downloaded' report file written into this report's own folder."""
    d = report_folder(module_id, report_id)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    f = d / f"report_{ts}.txt"
    f.write_text(
        f"DOWNLOADED REPORT (demo)\nModule ID: {module_id}\nReport ID: {report_id}\n"
        f"Downloaded: {datetime.now():%Y-%m-%d %H:%M:%S}\n", encoding="utf-8")
    print(f"   💾 downloaded file: output/{module_id}_{report_id}/{f.name}")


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
    WebDriverWait(driver, 15).until(EC.visibility_of_element_located((By.CSS_SELECTOR, "#boRows .boChk")))
    save_report_params(module_id, report_id)   # carry these to the Report Download app
    print(f"   Web 3: filled Module '{module_id}' / Report '{report_id}', clicked OK.")
    time.sleep(WEB_PAUSE)


def tick_bo_and_commit(driver):
    # multiple BO rows may appear — select the one with the LATEST 'Generated' time
    rows = driver.find_elements(By.CSS_SELECTOR, "#boRows tr")
    latest_row, latest_t = None, ""
    for r in rows:
        try:
            t = r.find_element(By.CSS_SELECTOR, ".boTime").text.strip()
        except Exception:
            continue
        if t > latest_t:                 # 'YYYY-MM-DD HH:MM:SS' sorts correctly as text
            latest_t, latest_row = t, r
    if latest_row is None:
        raise RuntimeError("No BO rows found to select.")
    latest_row.find_element(By.CSS_SELECTOR, ".boChk").click()
    print(f"   Web 4: selected LATEST BO (generated {latest_t}).")
    time.sleep(WEB_PAUSE)

    driver.find_element(By.XPATH, "//button[normalize-space()='Commit']").click()
    print("   Web 5: clicked Commit.")
    time.sleep(WEB_PAUSE)        # let the Yes/No confirm be visible

    # a Yes/No confirmation appears -> click Yes
    WebDriverWait(driver, 10).until(EC.element_to_be_clickable((By.ID, "confirmYes"))).click()
    print("   Web 5b: clicked 'Yes' on the confirm.")
    time.sleep(WEB_PAUSE)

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

    driver.close()                  # close the popup tab (keeps tabs clean when looping)
    driver.switch_to.window(main)   # back to home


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
        [sys.executable, REPORT_DOWNLOAD_APP],   # no prefill — we type the IDs below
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
    print("   Desktop: Report Download opened.")

    # locate Module ID + Report ID (editable fields, NOT the DP ID or the date fields),
    # clear them, then TYPE the values — visible, and works whether or not the app prefilled.
    MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

    def _value(e):
        try:
            return (e.window_text() or "").strip()
        except Exception:
            return ""

    targets = []
    for e in dlg.descendants(control_type="Edit"):
        v = _value(e)
        if v == "74200":                      # DP ID (read-only)
            continue
        if any(m in v for m in MONTHS):        # Business Date From / To
            continue
        targets.append(e)

    if len(targets) >= 2:
        for field, value, label in ((targets[0], module_id, "Module"),
                                    (targets[1], report_id, "Report")):
            try:
                field.set_edit_text("")        # clear first so you can SEE it type
                time.sleep(0.4)
                field.set_edit_text(value)
                time.sleep(WEB_PAUSE)
                print(f"   Desktop: typed {label} ID '{value}'.")
            except Exception as e:
                print(f"   ❌ Could not type into {label} field (COM {e}).")
                print("      That field is READ-ONLY. Update report_download_app.py in the")
                print("      'Cdsl demo app' folder so Module/Report use field(\"\", readonly=False, ...).")
    else:
        print(f"   ⚠️ expected 2 fields (Module, Report), found {len(targets)} — check the window.")

    # click Download (UIA invoke, fallback to click)
    btn = dlg.child_window(title="Download", control_type="Button")
    try:
        btn.invoke()
    except Exception:
        btn.click_input()
    print("   Desktop: clicked Download.")
    time.sleep(WEB_PAUSE)

    # handle whatever popup(s) appear automatically (e.g. 'Download Complete' -> OK)
    handle_dialog(timeout=15)
    write_download_file(module_id, report_id)      # proof: report downloaded

    # close the app so the next report starts fresh
    try:
        dlg.child_window(title="Cancel", control_type="Button").invoke()
    except Exception:
        try:
            dlg.close()
        except Exception:
            pass
    print("   Desktop: Report Download closed.")


def process_one_report(driver, module_id, report_id):
    """One full cycle: Report Setup -> Report Download for a single Module/Report ID."""
    # --- Report Setup ---
    open_report_setup(driver)
    fill_and_ok(driver, module_id, report_id)
    tick_bo_and_commit(driver)
    write_setup_success(module_id, report_id)      # proof: setup committed
    print("   Report Setup committed.")
    # --- Report Download (same Module/Report ID) ---
    open_report_download(driver)
    download_report_desktop(module_id, report_id)


def run(reports=None, keep_open=True):
    """Loop over every report in REPORTS: Setup -> Download for each. Returns True on success."""
    reports = reports or REPORTS or [{"module_id": WEB_MODULE_ID, "report_id": WEB_REPORT_ID}]

    driver = open_cdas_home()
    try:
        for i, rep in enumerate(reports, 1):
            module_id, report_id = rep["module_id"], rep["report_id"]
            print(f"\n=== Report {i}/{len(reports)}: Module '{module_id}', Report '{report_id}' ===")
            process_one_report(driver, module_id, report_id)
            print(f"   ✅ Report {i} done.")
        print("\n✅ All reports processed.")
        if keep_open:
            input("Press Enter to close the browser...")
        return True
    finally:
        if not keep_open:
            driver.quit()


if __name__ == "__main__":
    run()