"""
Popup/dialog dispatcher for pywinauto automation.

Idea: you can't tell dialogs apart by "it's a popup" - you tell them apart by their
TITLE or their MESSAGE TEXT, and you click the button whose TEXT you want.

Define rules as (signature, button):
  - signature = a word/phrase that appears in the dialog's title or body
  - button    = the exact button text to click on that dialog

So 'Open this file' -> click 'Open', 'Are you sure' -> click 'Yes', everything else -> 'OK'.
"""
import time
from pywinauto import Desktop

# order matters: first matching rule wins
DIALOG_RULES = [
    ("open this file",     "Open"),    # browser download prompt
    ("are you sure",       "Yes"),     # confirm
    ("do you want to open","Open"),    # another download wording
    ("download complete",  "OK"),      # info
    ("error",              "OK"),      # error box
    ("success",            "OK"),      # success box
    # add your own:  ("some text in the dialog", "ButtonToClick"),
]


def _dialog_text(win):
    """Title + all static text inside the window, lowercased - used to identify the dialog."""
    parts = [win.window_text() or ""]
    try:
        for t in win.descendants(control_type="Text"):
            parts.append(t.window_text() or "")
    except Exception:
        pass
    return " ".join(parts).lower()


def _click_button(win, button):
    """Click the button by exact title, else any button containing that word."""
    try:
        win.child_window(title=button, control_type="Button").click_input()
        return True
    except Exception:
        pass
    try:
        for b in win.descendants(control_type="Button"):
            if button.lower() in (b.window_text() or "").lower():
                b.click_input()
                return True
    except Exception:
        pass
    return False


def handle_dialog(rules=DIALOG_RULES, timeout=20, poll=0.5, backend="uia"):
    """
    Wait up to `timeout`s for a dialog matching a rule, then click its button.
    Returns (signature, button) on success, or None if nothing matched in time.
    """
    end = time.time() + timeout
    while time.time() < end:
        for w in Desktop(backend=backend).windows():
            try:
                text = _dialog_text(w)
            except Exception:
                continue
            for sig, button in rules:
                if sig in text:
                    if _click_button(w, button):
                        print(f"   dialog '{sig}' -> clicked '{button}'")
                        return (sig, button)
        time.sleep(poll)
    return None


if __name__ == "__main__":
    # demo: open an app with a popup, then run this to auto-handle it
    print("Watching for a known dialog for 20s...")
    print(handle_dialog() or "   (no known dialog appeared)")