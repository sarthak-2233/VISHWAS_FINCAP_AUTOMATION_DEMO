"""
Automation for the CDSL mock app (cdsl_qt.py), using pywinauto.

WATCH IT:
  1) Window A:  python cdsl_qt.py        # open the app, leave it on Screen 1
  2) Window B:  uv run automate_qt.py    # watch it drive Screen 1 -> 2 -> 3

Qt exposes a real UIA tree, so controls are found by name/type - the same way
your automation will work against the real CDSL app. Raise PAUSE to slow it.
"""

import os
import re
import sys
import time
import requests
from dotenv import load_dotenv
from pywinauto import Application
from captcha import solve_captcha_image   # your OCR function, kept in its own module

load_dotenv()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

APP_TITLE          = "CDSLSecureapp"
VERIFY_PASSWORD    = "cdsl@123"
WEB_PASSWORD       = "cdsl@123"
PAUSE              = 1.0
MAX_CAPTCHA_TRIES  = 3    # OCR can misread; retry with a fresh image


def send_telegram_alert(message: str, screenshot_path: str = None):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("⚠️  Telegram credentials missing.")
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": message}, timeout=10)
        if screenshot_path and os.path.exists(screenshot_path):
            url_photo = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
            with open(screenshot_path, "rb") as photo:
                requests.post(url_photo,
                              data={"chat_id": TELEGRAM_CHAT_ID, "caption": "Screenshot at failure"},
                              files={"photo": photo}, timeout=15)
        print("📨 Telegram alert sent.")
    except Exception as e:
        print(f"⚠️  Could not send Telegram alert: {e}")


def save_shot(dlg, path):
    try:
        dlg.capture_as_image().save(path)
    except Exception as e:
        print(f"   (screenshot failed: {e})")


def dismiss_dialog(app, title, wait=2):
    try:
        d = app.window(title=title)
        if d.exists(timeout=wait):
            txt = ""
            try:
                txt = d.child_window(control_type="Text").window_text()
            except Exception:
                pass
            try:
                d.child_window(title="OK", control_type="Button").click_input()
            except Exception:
                pass
            return txt or title
    except Exception:
        pass
    return None


def attempt_login(app, verify_pwd: str, web_pwd: str) -> bool:
    dlg = app.window(title=APP_TITLE)
    dlg.wait("visible ready", timeout=10)
    dlg.set_focus()
    time.sleep(0.3)

    # guard: must be on Screen 1
    if not dlg.child_window(title="Submit", control_type="Button").exists(timeout=3):
        raise RuntimeError("App is not on Screen 1 (no 'Submit' button). Restart cdsl_qt.py.")

    # ---- Screen 1 ----
    # Qt doesn't surface accessibleName on edits, and only one Edit is visible
    # on Screen 1, so target it by type (visible_only is on by default).
    pwd = dlg.child_window(control_type="Edit")
    pwd.set_edit_text(verify_pwd)
    time.sleep(PAUSE)
    dlg.child_window(title="Submit", control_type="Button").click_input()
    print("   Screen 1: password submitted")
    time.sleep(PAUSE)

    err = dismiss_dialog(app, "Error")
    if err:
        print(f"   Flash: {err}")
        return False

    # ---- Screen 2 ----
    cdas = dlg.child_window(title="CDAS New", control_type="Button")
    cdas.wait("exists", timeout=8)
    time.sleep(PAUSE)
    cdas.click_input()
    print("   Screen 2: opened CDAS New")
    time.sleep(PAUSE)

    # ---- Screen 3 ----
    dlg.child_window(title="Login", control_type="Button").wait("exists", timeout=8)
    time.sleep(0.4)

    # editable fields only: skip the pre-filled (read-only) Login Id / DP Id.
    # creation order of the remaining two: [0] = password, [1] = captcha entry.
    def val(e):
        try:
            return (e.window_text() or "").strip()
        except Exception:
            return ""
    edits = [e for e in dlg.descendants(control_type="Edit")
             if val(e) not in ("VIBHANSHU456", "74200")]
    pwd_field, cap_field = edits[0], edits[1]

    pwd_field.set_edit_text(web_pwd)
    time.sleep(PAUSE)

    # screenshot the captcha image, OCR it, type it; retry with a fresh image on misread
    for tryi in range(1, MAX_CAPTCHA_TRIES + 1):
        cap_img = dlg.child_window(title="CaptchaImage")
        cap_img.wait("exists", timeout=5)
        # captcha detected -> call your OCR function on the screenshot of the image
        guess = solve_captcha_image(cap_img.capture_as_image()).upper()
        print(f"   Screen 3: OCR try {tryi} -> '{guess}'")

        cap_field.set_edit_text(guess)
        time.sleep(PAUSE)
        dlg.child_window(title="Login", control_type="Button").click_input()
        print("   Screen 3: login submitted")
        time.sleep(PAUSE)

        if app.window(title="Success").exists(timeout=4):
            print(f"   Flash: {dismiss_dialog(app, 'Success')}")
            return True

        # captcha wrong -> dismiss the error, get a fresh image, retry
        print(f"   Flash: {dismiss_dialog(app, 'Error')}")
        if tryi < MAX_CAPTCHA_TRIES:
            dlg.child_window(title="Change the Picture Displayed", control_type="Button").click_input()
            time.sleep(PAUSE)

    return False


app = None
try:
    print("1. Connecting to the already-open app...")
    app = Application(backend="uia").connect(title=APP_TITLE, timeout=20)
    print(f"2. Connected to '{APP_TITLE}'.")

    login_ok = attempt_login(app, VERIFY_PASSWORD, WEB_PASSWORD)

    if login_ok:
        print("✅ Login Successful!")
    else:
        print("❌ Login failed. Sending alert to Telegram...")
        shot = "login_failure.png"
        save_shot(app.window(title=APP_TITLE), shot)
        send_telegram_alert(
            "❌ Login FAILED on CDSLSecureapp (mock)\nAction required: check password / captcha.",
            screenshot_path=shot,
        )
        print("🛑 Exiting script due to failure.")
        sys.exit()

except Exception as e:
    print("\n❌ AN ERROR OCCURRED:")
    print(e)
    shot = None
    if app:
        try:
            shot = "error_screenshot.png"
            save_shot(app.window(title=APP_TITLE), shot)
        except Exception:
            pass
        try:
            print("\n---- CONTROL TREE (paste this if it still fails) ----")
            app.window(title=APP_TITLE).print_control_identifiers(depth=5)
        except Exception:
            pass
    send_telegram_alert(f"🚨 Script error:\n{e}", screenshot_path=shot)
    sys.exit()

finally:
    print("Done — app left open so you can watch it.")