"""The login flow, one function per screen."""
import os
import time

from config import PAUSE, MAX_CAPTCHA_TRIES, MANUAL_WAIT_SECONDS, READONLY_VALUES, LOGIN_FLAG
from ui import main_window, dismiss_dialog, save_shot
from notifier import send_telegram_alert
from captcha import solve_captcha_image   # your OCR module


# ---------- login-flag helpers ----------
def clear_login_flag():
    try:
        os.remove(LOGIN_FLAG)
    except FileNotFoundError:
        pass
    except Exception:
        pass


def login_succeeded():
    return os.path.exists(LOGIN_FLAG)


# ---------- generic helpers ----------
def _click_button(dlg, title):
    """Click a button reliably: UIA Invoke first (no mouse/focus needed), then a physical click."""
    try:
        btn = dlg.child_window(title=title, control_type="Button")
    except Exception:
        return False
    try:                       # 1) pywinauto invoke()
        btn.invoke()
        return True
    except Exception:
        pass
    try:                       # 2) raw InvokePattern
        btn.iface_invoke.Invoke()
        return True
    except Exception:
        pass
    try:                       # 3) physical click
        btn.click_input()
        return True
    except Exception:
        return False


def _field_value(field):
    try:
        return (field.window_text() or "").strip()
    except Exception:
        return ""


def _is_logged_in(app):
    """Login happened — via the durable flag (new app) OR a Success popup (any app)."""
    if login_succeeded():          # robust: file on disk, written before the popup
        return True
    # fallback for the OLD app (no flag): look for the Success popup at app and desktop level
    try:
        if app.window(title="Success").exists(timeout=0.4):
            return True
    except Exception:
        pass
    try:
        from pywinauto import Desktop
        if Desktop(backend="uia").window(title="Success").exists(timeout=0.4):
            return True
    except Exception:
        pass
    return False


def _wait_outcome(app, seconds):
    """Wait up to `seconds` for login (flag/popup) or an Error popup. Return 'success'/'error'/'none'."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if _is_logged_in(app):
            try:
                dismiss_dialog(app, "Success")
            except Exception:
                pass
            return "success"
        try:
            if app.window(title="Error").exists(timeout=0.2):
                dismiss_dialog(app, "Error")
                return "error"
        except Exception:
            pass
        time.sleep(0.2)
    return "none"


def _announce_success(app, message):
    """Telegram alert WITH a screenshot for the confirmed phase."""
    shot = "login_success.png"
    save_shot(main_window(app), shot)
    send_telegram_alert(message, screenshot_path=shot)


# ---------- Screen 1 ----------
def verify_password(app, dlg, pwd) -> bool:
    if not dlg.child_window(title="Submit", control_type="Button").exists(timeout=3):
        raise RuntimeError("App is not on Screen 1 (no 'Submit' button). Restart cdsl_qt.py.")

    dlg.child_window(control_type="Edit").set_edit_text(pwd)   # only one Edit on Screen 1
    time.sleep(PAUSE)
    _click_button(dlg, "Submit")
    print("   Screen 1: password submitted")
    time.sleep(PAUSE)

    err = dismiss_dialog(app, "Error")
    if err:
        print(f"   Flash: {err}")
        return False
    return True


# ---------- Screen 2 ----------
def open_cdas_new(dlg):
    dlg.child_window(title="CDAS New", control_type="Button").wait("exists", timeout=8)
    time.sleep(PAUSE)
    _click_button(dlg, "CDAS New")
    print("   Screen 2: opened CDAS New")
    time.sleep(PAUSE)


# ---------- Screen 3 ----------
def _editable_fields(dlg):
    """(password_field, captcha_field) — skip the read-only Login Id / DP Id."""
    def val(e):
        try:
            return (e.window_text() or "").strip()
        except Exception:
            return ""
    edits = [e for e in dlg.descendants(control_type="Edit")
             if val(e) not in READONLY_VALUES]
    return edits[0], edits[1]


def wait_for_manual_captcha(app, dlg, cap_field, last_guess, timeout=MANUAL_WAIT_SECONDS) -> bool:
    """OCR failed: alert ONCE, then WAIT. YOU type the captcha and click Login yourself
    (take as many tries as you need). The script only detects your successful login and
    continues — it does not touch the form or submit for you."""
    # the OCR submit might already have succeeded but detection lagged - quick check
    if _wait_outcome(app, 2) == "success":
        print("   ✅ Login already succeeded.")
        _announce_success(app, "✅ CDSL automation: login confirmed. (log)")
        return True

    shot = "captcha_manual.png"
    save_shot(main_window(app), shot)
    send_telegram_alert(
        "⚠️ CDSL automation: OCR could not read the captcha.\n"
        "Please type the captcha and click Login yourself — the script continues once you're in.",
        screenshot_path=shot,
    )
    print(f"   OCR failed — waiting up to {timeout}s (~{timeout // 3600}h) for you to log in manually...")

    deadline = time.time() + timeout
    next_beat = time.time() + 30
    while time.time() < deadline:
        if _is_logged_in(app):
            try:
                dismiss_dialog(app, "Success")
            except Exception:
                pass
            print("   ✅ Manual login detected.")
            _announce_success(app, "✅ CDSL automation: manual login succeeded — continuing. (log)")
            return True

        if time.time() >= next_beat:
            print(f"   ...still waiting for you to log in ({int(deadline - time.time())}s left)")
            next_beat = time.time() + 30
        time.sleep(0.5)

    send_telegram_alert(f"❌ CDSL automation: no manual login within {timeout}s — giving up.")
    print("   Manual entry timed out.")
    return False


def login_with_captcha(app, dlg, web_pwd) -> bool:
    dlg.child_window(title="Login", control_type="Button").wait("exists", timeout=8)
    time.sleep(0.4)

    pwd_field, cap_field = _editable_fields(dlg)
    pwd_field.set_edit_text(web_pwd)
    time.sleep(PAUSE)

    guess = ""
    for tryi in range(1, MAX_CAPTCHA_TRIES + 1):
        cap_img = dlg.child_window(title="CaptchaImage")
        cap_img.wait("exists", timeout=5)
        guess = solve_captcha_image(cap_img.capture_as_image())   # keep case (case-sensitive)
        print(f"   Screen 3: OCR try {tryi}/{MAX_CAPTCHA_TRIES} -> '{guess}'")

        cap_field.set_edit_text(guess)
        time.sleep(PAUSE)
        _click_button(dlg, "Login")
        print("   Screen 3: login submitted")

        res = _wait_outcome(app, 6)
        if res == "success":
            print("   ✅ OCR captcha correct — logged in.")
            _announce_success(app, f"✅ CDSL automation: OCR solved the captcha ('{guess}') and logged in. (log)")
            return True
        print(f"   captcha result: {res}")
        if tryi < MAX_CAPTCHA_TRIES:
            _click_button(dlg, "Change the Picture Displayed")
            time.sleep(PAUSE)

    return wait_for_manual_captcha(app, dlg, cap_field, guess)


# ---------- orchestrator ----------
def attempt_login(app, verify_pwd, web_pwd) -> bool:
    """Walk Screen 1 -> 2 -> 3. Returns True on successful login (auto or manual)."""
    clear_login_flag()   # drop any stale success flag
    dlg = main_window(app)
    dlg.wait("visible ready", timeout=10)
    dlg.set_focus()
    time.sleep(0.3)

    if not verify_password(app, dlg, verify_pwd):
        return False
    open_cdas_new(dlg)
    return login_with_captcha(app, dlg, web_pwd)