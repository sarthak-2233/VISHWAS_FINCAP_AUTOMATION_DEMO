"""pywinauto UI helpers: connect, screenshot, dialogs."""
from pywinauto import Application

from config import APP_TITLE


def connect_app(timeout: int = 20):
    """Attach to the already-open app window by title."""
    print("1. Connecting to the already-open app...")
    app = Application(backend="uia").connect(title=APP_TITLE, timeout=timeout)
    print(f"2. Connected to '{APP_TITLE}'.")
    return app


def main_window(app):
    return app.window(title=APP_TITLE)


def save_shot(dlg, path):
    """Screenshot a window (needs Pillow)."""
    try:
        dlg.capture_as_image().save(path)
    except Exception as e:
        print(f"   (screenshot failed: {e})")


def dismiss_dialog(app, title, wait=2):
    """If a popup with this title is open, read its text, click OK, return the text."""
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


def dump_control_tree(app, depth=5):
    """Print the live UIA tree (useful when a selector stops matching)."""
    try:
        print("\n---- CONTROL TREE (paste this if it still fails) ----")
        main_window(app).print_control_identifiers(depth=depth)
    except Exception:
        pass