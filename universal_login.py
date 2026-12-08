r"""
universal_login.py - open ANY Windows app, fill username / password / CAPTCHA, click Login.

Usage:
  uv run universal_login.py "C:\path\to\app.exe" --user USER
  uv run universal_login.py "C:\path\to\app.exe" --user USER --learn   (re-teach the fields)
Password: --password, or env var APP_PASS, or typed at the prompt (hidden).
Works with .exe, .lnk, .bat and .ps1 paths.

How it works:
  1. Starts the app and waits for a new window that contains text boxes.
  2. Auto-detects username, password, CAPTCHA image + box, Refresh and Login buttons.
     Anything it can't find, it asks you to point at with the mouse ONCE and saves
     to profiles/<app>.json. Next runs are fully automatic.
  3. Reads the CAPTCHA with Tesseract, logs in, retries on a wrong CAPTCHA, and
     stops at once on a wrong username/password (avoids account lockout).
No passwords are saved in the profile.
"""
import argparse
import ctypes
import ctypes.wintypes
import getpass
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time

import pytesseract
from PIL import Image, ImageGrab, ImageOps
from pywinauto import Desktop, keyboard, mouse

TESSERACT_EXE = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_DIR = os.path.join(HERE, "profiles")
DEBUG_DIR = os.path.join(HERE, "captcha_debug")

DEFAULT_CAPTCHA = {
    "allowed": "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789",
    "min_len": 3,
    "max_len": 15,
    "threshold": 140,      # 0-255 black/white cut-off; null to skip
}

RX = {
    "username": re.compile(r"user|login\s*id|client\s*(id|code)|email|e-mail|mobile|name", re.I),
    "password": re.compile(r"pass|pwd|\bpin\b", re.I),
    "captcha_box": re.compile(r"captcha|security\s*code|verification|image\s*(text|code)|"
                              r"enter\s*(the\s*)?(code|text|characters)", re.I),
    "login": re.compile(r"^\W*(log\s*-?\s*in|sign\s*-?\s*in|submit|ok|enter|connect|go)\W*$", re.I),
    "refresh": re.compile(r"refresh|reload|new\s*code|change|\u21bb|\u27f3", re.I),
    "error": re.compile(r"invalid|wrong|incorrect|error|fail|denied|locked|expired|"
                        r"mismatch|not\s+match", re.I),
    "bad_captcha": re.compile(r"captcha|security\s*code|verification", re.I),
    "bad_cred": re.compile(r"password|user|login\s*id|credential|locked|disabled|expired", re.I),
}

ROLES = [  # (role, prompt, required)
    ("username", "USERNAME box", True),
    ("password", "PASSWORD box", True),
    ("captcha_img", "CAPTCHA IMAGE", False),
    ("captcha_box", "box where the CAPTCHA is typed", False),
    ("refresh", "CAPTCHA REFRESH button", False),
    ("login", "LOGIN button", False),
]


def log(msg):
    print(msg, flush=True)


def esc(text):
    """Escape characters that type_keys treats as special keys."""
    return "".join("{%s}" % c if c in "+^%~(){}[]" else c for c in text)


def cursor_pos():
    pt = ctypes.wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def center(r):
    return (r.left + r.right) / 2, (r.top + r.bottom) / 2


def dist(a, b):
    (ax, ay), (bx, by) = center(a.rectangle()), center(b.rectangle())
    return math.hypot(ax - bx, ay - by)


def visible(ctrls):
    out = []
    for c in ctrls:
        try:
            if c.is_visible():
                out.append(c)
        except Exception:
            pass
    return out


def describe(c):
    ei = c.element_info
    return f"{ei.control_type} auto_id={ei.automation_id!r} name={ei.name!r}"


# ---------------- launching & finding the login window ----------------
def launch(path):
    cwd = os.path.dirname(path)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".exe":
        subprocess.Popen([path], cwd=cwd)
    elif ext == ".ps1":
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                          "-WindowStyle", "Hidden", "-File", path], cwd=cwd)
    else:
        os.startfile(path)            # .lnk, .bat, etc.


def is_password(ctrl):
    try:
        return bool(ctrl.element_info.element.CurrentIsPassword)
    except Exception:
        return False


def edits_of(winw):
    eds = [e for e in visible(winw.descendants(control_type="Edit")) if e.is_enabled()]
    return sorted(eds, key=lambda c: (c.rectangle().top, c.rectangle().left))


def wait_login_window(desk, before, title_re, timeout):
    end = time.time() + timeout
    while time.time() < end:
        for w in desk.windows(visible_only=True):
            try:
                titled = bool(title_re) and re.search(title_re, w.window_text() or "")
                if w.handle in before and not titled:
                    continue
                eds = edits_of(w)
                if eds and (titled or any(is_password(e) for e in eds) or len(eds) >= 2):
                    return desk.window(handle=w.handle)
            except Exception:
                continue
        time.sleep(1)
    return None


# ---------------- auto-detection ----------------
def label_for(ctrl, texts):
    parts = []
    ei = ctrl.element_info
    parts += [ei.name or "", ei.automation_id or ""]
    r = ctrl.rectangle()
    _, cy = center(r)
    best, best_d = None, 10 ** 9
    for t in texts:
        tr = t.rectangle()
        _, ty = center(tr)
        if tr.right <= r.left + 5 and abs(ty - cy) < max(r.height(), 20):    # label on the left
            d = r.left - tr.right
        elif tr.bottom <= r.top + 5 and abs(tr.left - r.left) < 150:        # label above
            d = (r.top - tr.bottom) + 50
        else:
            continue
        if d < best_d:
            best, best_d = t, d
    if best:
        parts.append(best.window_text() or "")
    return " ".join(parts).lower()


def looks_like_captcha(c):
    r = c.rectangle()
    w, h = r.width(), r.height()
    if not (50 <= w <= 400 and 18 <= h <= 150 and w >= 1.5 * h):
        return False
    try:
        return len(c.children()) == 0
    except Exception:
        return True


def detect(winw):
    edits = edits_of(winw)
    texts = visible(winw.descendants(control_type="Text"))
    buttons = [b for b in visible(winw.descendants(control_type="Button")) if b.is_enabled()]
    hints = [label_for(e, texts) for e in edits]
    idx = list(range(len(edits)))
    found = {}

    pw = [i for i in idx if is_password(edits[i])] or \
         [i for i in idx if RX["password"].search(hints[i])]
    p = pw[0] if pw else None
    if p is not None:
        found["password"] = edits[p]
    rest = [i for i in idx if i != p]

    cap = [i for i in rest if RX["captcha_box"].search(hints[i])]
    usr = [i for i in rest if i not in cap and RX["username"].search(hints[i])]
    if not usr and p is not None:
        usr = [i for i in rest if i < p and i not in cap][-1:]   # box just above password
    if not usr:
        usr = [i for i in rest if i not in cap][:1]
    if usr:
        found["username"] = edits[usr[0]]

    imgs = [c for c in visible(winw.descendants())
            if c.element_info.control_type in ("Image", "Pane") and looks_like_captcha(c)]
    if not cap and imgs:              # unlabeled CAPTCHA box: nearest spare box to an image
        spare = [i for i in rest if i not in usr]
        if spare:
            cap = [min(spare, key=lambda i: min(dist(edits[i], im) for im in imgs))]
    if cap:
        found["captcha_box"] = edits[cap[0]]
        if imgs:
            found["captcha_img"] = min(imgs, key=lambda im: dist(im, edits[cap[0]]))

    names = [(b.window_text() or "").strip() for b in buttons]
    li = [i for i, n in enumerate(names) if RX["login"].search(n)]
    if li:
        found["login"] = buttons[li[0]]
    ri = [i for i, n in enumerate(names) if RX["refresh"].search(n) and i not in li]
    if ri:
        found["refresh"] = buttons[ri[0]]
    return found


# ---------------- locators (saved in profile) ----------------
def locator(ctrl, winw):
    ei = ctrl.element_info
    wr, r = winw.rectangle(), ctrl.rectangle()
    loc = {"rel": [r.left - wr.left, r.top - wr.top, r.width(), r.height()]}
    if ei.automation_id:
        loc["auto_id"] = ei.automation_id
    if ei.control_type:
        loc["control_type"] = ei.control_type
    if ei.name and ei.control_type in ("Button", "Text"):
        loc["title"] = ei.name
    return loc


class PosTarget:
    """Fallback for controls the app doesn't expose: works by position in the window."""

    def __init__(self, win, rel):
        self.win, self.rel = win, rel

    def rect(self):
        wr = self.win.rectangle()
        dx, dy, w, h = self.rel
        return wr.left + dx, wr.top + dy, wr.left + dx + w, wr.top + dy + h

    def click(self):
        l, t, r, b = self.rect()
        mouse.click(coords=((l + r) // 2, (t + b) // 2))

    def capture(self):
        return ImageGrab.grab(bbox=self.rect())


def resolve(win, loc):
    if loc.get("auto_id"):
        spec = {"auto_id": loc["auto_id"], "found_index": 0}
        if loc.get("control_type"):
            spec["control_type"] = loc["control_type"]
        c = win.child_window(**spec)
        if c.exists(timeout=2):
            return c.wrapper_object()
    if loc.get("title") and loc.get("control_type"):
        c = win.child_window(title=loc["title"], control_type=loc["control_type"], found_index=0)
        if c.exists(timeout=1):
            return c.wrapper_object()
    return PosTarget(win, loc["rel"])


def do_click(t):
    t.click() if isinstance(t, PosTarget) else t.click_input()


def do_type(t, text):
    clear = "{END}+{HOME}{BACKSPACE}"
    if isinstance(t, PosTarget):
        t.click()
        keyboard.send_keys(clear + esc(text), with_spaces=True)
        return
    try:
        t.set_edit_text("")
    except Exception:
        pass
    t.click_input()
    t.type_keys(clear + esc(text), with_spaces=True)


def do_capture(t):
    return t.capture() if isinstance(t, PosTarget) else t.capture_as_image()


# ---------------- teach mode ----------------
def learn(desk, win, roles):
    winw = win.wrapper_object()
    wr = winw.rectangle()
    win_area = wr.width() * wr.height()
    log("\n🎓 Teach mode: move the mouse over each item in the app, then press Enter HERE.")
    log("   Type s + Enter to skip optional items.\n")
    learned = {}
    for role, prompt, required in ROLES:
        if role not in roles:
            continue
        while True:
            ans = input(f"  -> {prompt}{'' if required else ' (optional)'}: ").strip().lower()
            if ans == "s":
                if required:
                    log("     this one is required")
                    continue
                break
            x, y = cursor_pos()
            wr = winw.rectangle()
            try:
                el = desk.from_point(x, y)
                er = el.rectangle()
                usable = er.width() * er.height() < 0.5 * win_area
            except Exception:
                el, usable = None, False
            if usable:
                loc = locator(el, winw)
            elif role == "captcha_img":
                input("     Control not readable. Hover TOP-LEFT corner of the image, Enter: ")
                x1, y1 = cursor_pos()
                input("     Hover BOTTOM-RIGHT corner of the image, Enter: ")
                x2, y2 = cursor_pos()
                loc = {"rel": [x1 - wr.left, y1 - wr.top, x2 - x1, y2 - y1]}
            else:
                loc = {"rel": [x - wr.left - 5, y - wr.top - 5, 10, 10]}
            learned[role] = loc
            log(f"     saved {loc}")
            break
    return learned


# ---------------- OCR ----------------
def ocr(img, attempt, cfg):
    os.makedirs(DEBUG_DIR, exist_ok=True)
    img.save(os.path.join(DEBUG_DIR, f"attempt{attempt}_raw.png"))
    g = ImageOps.autocontrast(img.convert("L"))
    g = g.resize((g.width * 3, g.height * 3), Image.Resampling.LANCZOS)
    if cfg.get("threshold") is not None:
        th = cfg["threshold"]
        g = g.point(lambda p: 255 if p > th else 0)
    g.save(os.path.join(DEBUG_DIR, f"attempt{attempt}_processed.png"))
    allowed = cfg["allowed"]
    raw = pytesseract.image_to_string(g, config=f"--psm 8 -c tessedit_char_whitelist={allowed}")
    return "".join(ch for ch in raw if ch in allowed)


# ---------------- result detection ----------------
def texts_of(w):
    try:
        return " | ".join(t.window_text() for t in w.descendants(control_type="Text")
                          if t.window_text())
    except Exception:
        return ""


def dismiss(w):
    try:
        btn = w.child_window(title_re="(?i)ok|yes|close|retry", control_type="Button", found_index=0)
        if btn.exists(timeout=1):
            btn.click_input()
            return
    except Exception:
        pass
    try:
        w.set_focus()
        keyboard.send_keys("{ENTER}")
    except Exception:
        pass


def wait_result(desk, win, before, success_title, timeout=12):
    start = time.time()
    while time.time() - start < timeout:
        time.sleep(0.5)
        try:
            winw = win.wrapper_object()
            if not winw.is_visible():
                return "ok", "login window closed"
        except Exception:
            return "ok", "login window closed"
        if success_title and desk.window(title_re=success_title).exists(timeout=0):
            return "ok", "success window found"

        popups = [c for c in winw.children() if c.element_info.control_type == "Window"]
        for w in desk.windows(visible_only=True):
            if w.handle not in before and w.handle != winw.handle \
                    and w.element_info.control_type == "Window":
                popups.append(w)
        for pop in popups:
            msg = f"{pop.window_text()} | {texts_of(pop)}"
            if RX["error"].search(msg):
                dismiss(pop)
                return "fail", msg
            if not edits_of(pop):
                return "ok", f"new window: {pop.window_text()}"

        if time.time() - start > 3:                       # inline error label
            inline = [t for t in texts_of(winw).split(" | ") if RX["error"].search(t)]
            if inline:
                return "fail", inline[0]
    return "fail", "no response from app"


# ---------------- main ----------------
def get_credentials(args):
    user = args.user or os.environ.get("APP_USER") or input("Username: ")
    pwd = args.password or os.environ.get("APP_PASS") or getpass.getpass("Password: ")
    return user, pwd


def profile_path(app):
    stem = os.path.splitext(os.path.basename(app))[0]
    h = hashlib.md5(app.lower().encode()).hexdigest()[:6]
    return os.path.join(PROFILE_DIR, f"{stem}_{h}.json")


def main():
    ap = argparse.ArgumentParser(description="Open any Windows app and log in.")
    ap.add_argument("app", help="path to .exe / .lnk / .bat / .ps1")
    ap.add_argument("--user")
    ap.add_argument("--password")
    ap.add_argument("--learn", action="store_true", help="teach all fields again")
    ap.add_argument("--timeout", type=int, default=120, help="seconds to wait for the window")
    ap.add_argument("--attempts", type=int, default=3, help="max login attempts")
    ap.add_argument("--success-title", help="regex of window title shown after login")
    args = ap.parse_args()

    app = os.path.abspath(args.app)
    if not os.path.exists(app):
        sys.exit(f"❌ App not found: {app}")
    user, pwd = get_credentials(args)

    ppath = profile_path(app)
    profile = {}
    if os.path.exists(ppath):
        with open(ppath, encoding="utf-8") as f:
            profile = json.load(f)
    profile.setdefault("app", app)
    profile.setdefault("captcha", dict(DEFAULT_CAPTCHA))
    if args.success_title:
        profile["success_title"] = args.success_title

    desk = Desktop(backend="uia")
    before = {w.handle for w in desk.windows()}
    log(f"🚀 Starting {os.path.basename(app)} ...")
    launch(app)
    win = wait_login_window(desk, before, profile.get("window_title"), args.timeout)
    if win is None:
        sys.exit("❌ No login window with text boxes appeared")
    win.set_focus()
    time.sleep(1.5)                                    # let the window (and CAPTCHA) render
    winw = win.wrapper_object()
    log(f"✅ Login window: {winw.window_text()!r}")
    if winw.window_text():
        profile["window_title"] = "^" + re.escape(winw.window_text()) + "$"

    # ----- figure out where each field is -----
    if profile.get("fields") and not args.learn:
        log("📂 Using saved profile")
    else:
        found = {} if args.learn else detect(winw)
        for role, ctrl in found.items():
            log(f"   detected {role:12s} -> {describe(ctrl)}")
        need = ["username", "password"]
        if "captcha_box" in found and "captcha_img" not in found:
            need.append("captcha_img")
        missing = [r for r, _, _ in ROLES] if args.learn else [r for r in need if r not in found]
        fields = {r: locator(c, winw) for r, c in found.items()}
        if missing:
            log(f"⚠️ Could not detect: {', '.join(missing)}")
            fields.update(learn(desk, win, missing))
        profile["fields"] = fields
        os.makedirs(PROFILE_DIR, exist_ok=True)
        with open(ppath, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2)
        log(f"💾 Profile saved: {ppath}")

    t = {role: resolve(win, loc) for role, loc in profile["fields"].items()}
    has_captcha = "captcha_img" in t and "captcha_box" in t
    if has_captcha:
        if not os.path.isfile(TESSERACT_EXE):
            sys.exit(f"❌ CAPTCHA found but tesseract.exe missing at {TESSERACT_EXE}")
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_EXE
    if "login" not in t:
        log("ℹ️ No Login button known - will press Enter instead")

    # ----- log in -----
    cfg = profile["captcha"]
    for n in range(1, args.attempts + 1):
        log(f"\n--- Attempt {n}/{args.attempts} ---")
        win.set_focus()
        do_type(t["username"], user)
        do_type(t["password"], pwd)

        if has_captcha:
            time.sleep(0.5)
            code = ocr(do_capture(t["captcha_img"]), n, cfg)
            log(f"🔍 CAPTCHA read as {code!r}")
            if not (cfg["min_len"] <= len(code) <= cfg["max_len"]) and "refresh" in t:
                log("⚠️ Unreadable - refreshing CAPTCHA (not counted as a failed login)")
                do_click(t["refresh"])
                time.sleep(1)
                continue
            do_type(t["captcha_box"], code)

        before = {w.handle for w in desk.windows()}
        if "login" in t:
            do_click(t["login"])
        else:
            keyboard.send_keys("{ENTER}")

        status, msg = wait_result(desk, win, before, profile.get("success_title"))
        if status == "ok":
            log(f"✅ Login successful ({msg})")
            return
        log(f"❌ Login failed: {msg}")
        if RX["bad_captcha"].search(msg):
            time.sleep(1)
            continue
        if RX["bad_cred"].search(msg):
            sys.exit("🛑 Wrong username/password - stopping to avoid account lockout")
        time.sleep(1)

    sys.exit(f"🛑 Gave up after {args.attempts} attempts - CAPTCHA images in {DEBUG_DIR}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("\nStopped")
    except Exception as e:
        import traceback
        log(f"❌ Error: {e}")
        traceback.print_exc()