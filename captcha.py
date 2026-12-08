"""
CAPTCHA OCR helpers (Tesseract).  Windows only.

Reusable from other scripts:
    from captcha import solve_captcha_image      # OCR a PIL image  -> text
    from captcha import read_captcha             # OCR an image file -> text

Run standalone (the Notepad demo):  uv run captcha.py
"""
import os
import sys
import time
import zipfile
import subprocess
import traceback

import pytesseract
from PIL import Image, ImageOps
from pywinauto import Desktop

# --- 1. CONFIGURATION ---
HERE = os.path.dirname(os.path.abspath(__file__))
DOCX_FILE = os.path.join(HERE, "captcha.docx")
EXTRACTED_IMAGE = os.path.join(HERE, "extracted_captcha.png")
PROCESSED_IMAGE = os.path.join(HERE, "processed_captcha.png")  # open this to see what OCR sees
OUTPUT_FILE = os.path.join(HERE, "final_credentials.txt")

USERNAME = "vishwas_admin"
PASSWORD = "SuperSecretPassword123!"   # test value only - never real credentials

TESSERACT_DIR = r"C:\Program Files\Tesseract-OCR"
TESSERACT_EXE = os.path.join(TESSERACT_DIR, "tesseract.exe")
TESSDATA_DIR = os.path.join(TESSERACT_DIR, "tessdata")

ALLOWED = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
THRESHOLD = 140          # 0-255; tune if OCR is wrong, or set None to skip

_tesseract_ready = False


# --- 2. TESSERACT SETUP (fixes the tessdata error) ---
def setup_tesseract():
    if not os.path.isfile(TESSERACT_EXE):
        sys.exit(f"❌ tesseract.exe not found at {TESSERACT_EXE}")
    if not os.path.isfile(os.path.join(TESSDATA_DIR, "eng.traineddata")):
        sys.exit(f"❌ eng.traineddata missing in {TESSDATA_DIR} (see step 2 of the guide)")
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_EXE
    os.environ["TESSDATA_PREFIX"] = TESSDATA_DIR   # instead of --tessdata-dir in config
    print(f"✅ Tesseract {pytesseract.get_tesseract_version()} ready")


def _ensure_tesseract():
    """Run setup once, so callers don't have to remember to."""
    global _tesseract_ready
    if not _tesseract_ready:
        setup_tesseract()
        _tesseract_ready = True


# --- 3. OCR (reusable core) ---
def solve_captcha_image(img):
    """
    OCR a PIL.Image captcha and return the cleaned text.
    This is the function the automation calls when a captcha is detected.
    """
    _ensure_tesseract()
    img = img.convert("L")                                      # grayscale
    img = ImageOps.autocontrast(img)
    w, h = img.size
    img = img.resize((w * 3, h * 3), Image.Resampling.LANCZOS)  # upscale
    if THRESHOLD is not None:
        img = img.point(lambda p: 255 if p > THRESHOLD else 0)  # black & white
    try:
        img.save(PROCESSED_IMAGE)                               # inspect what OCR sees
    except Exception:
        pass

    config = f"--psm 8 -c tessedit_char_whitelist={ALLOWED}"    # single word, whitelist
    raw = pytesseract.image_to_string(img, config=config)
    return "".join(c for c in raw if c in ALLOWED)


def read_captcha(image_path):
    """OCR a captcha image file (convenience wrapper around solve_captcha_image)."""
    print("🔍 Reading CAPTCHA with OCR...")
    text = solve_captcha_image(Image.open(image_path))
    print(f"   -> OCR Result: {text!r}")
    if not text:
        raise RuntimeError(f"OCR returned nothing - check {PROCESSED_IMAGE}")
    return text


# --- 4. IMAGE EXTRACTION (for the standalone docx demo) ---
def extract_image_from_docx(docx_path, output_path):
    print(f"📄 Extracting image from {os.path.basename(docx_path)}...")
    with zipfile.ZipFile(docx_path) as docx:
        images = [f for f in docx.namelist() if f.startswith("word/media/")]
        if not images:
            raise RuntimeError("No images found in the Word document")
        print(f"   -> Found image: {images[0]}")
        with docx.open(images[0]) as src, open(output_path, "wb") as dst:
            dst.write(src.read())
    print("   -> Image extracted")


# --- 5. NOTEPAD HELPERS (standalone demo only) ---
def to_keys(text):
    """Make text safe for type_keys: escape special chars, newline -> ENTER."""
    out = []
    for c in text:
        if c in "+^%~(){}[]":
            out.append("{%s}" % c)
        elif c == "\n":
            out.append("{ENTER}")
        else:
            out.append(c)
    return "".join(out)


def find_editor(win):
    # Windows 11 Notepad = "Document", classic Notepad = "Edit"
    for ctype in ("Document", "Edit"):
        ed = win.child_window(control_type=ctype, found_index=0)
        if ed.exists(timeout=3):
            return ed
    raise RuntimeError("Notepad text area not found")


def find_save_dialog(desk, win):
    dlg = win.child_window(title_re="Save [Aa]s", control_type="Window")
    if dlg.exists(timeout=5):
        return dlg
    dlg = desk.window(title_re="Save [Aa]s")
    if dlg.exists(timeout=5):
        return dlg
    raise RuntimeError("Save As dialog not found")


def write_to_notepad(text):
    desk = Desktop(backend="uia")

    print("1. Starting Notepad...")
    subprocess.Popen(["notepad.exe"])
    win = desk.window(title_re=".*Notepad", found_index=0)   # works on Win10 and Win11
    win.wait("visible ready", timeout=15)
    win.set_focus()

    print("2. Typing the data...")
    editor = find_editor(win)
    editor.set_focus()
    editor.type_keys(to_keys(text), with_spaces=True, pause=0.01)

    print("3. Saving file...")
    if os.path.exists(OUTPUT_FILE):
        os.remove(OUTPUT_FILE)          # avoids the "replace file?" prompt
    editor.type_keys("^s")
    dlg = find_save_dialog(desk, win)
    dlg.child_window(auto_id="1001", control_type="Edit").set_edit_text(OUTPUT_FILE)
    dlg.child_window(auto_id="1", control_type="Button").click_input()   # Save button

    for _ in range(20):                 # wait up to 10 s for the file
        if os.path.exists(OUTPUT_FILE):
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("File was not saved")
    print(f"✅ Saved: {OUTPUT_FILE}")

    print("4. Closing Notepad...")
    win.close()


# --- MAIN (standalone demo) ---
def main():
    extract_image_from_docx(DOCX_FILE, EXTRACTED_IMAGE)
    captcha_text = read_captcha(EXTRACTED_IMAGE)

    final_output = (
        "--- AUTOMATION RESULTS ---\n"
        f"Username: {USERNAME}\n"
        f"Password: {PASSWORD}\n"
        f"CAPTCHA:  {captcha_text}\n"
        "--------------------------\n"
    )
    print("\n📝 Writing to Notepad:\n" + final_output)
    write_to_notepad(final_output)

    with open(OUTPUT_FILE, encoding="utf-8", errors="replace") as f:
        print("\n📂 File content check:\n" + f.read())


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ Error occurred: {e}")
        traceback.print_exc()