"""Central configuration for the CDSL automation."""
import os
import tempfile
from dotenv import load_dotenv

load_dotenv()

# durable success flag written by the app (cdsl_qt.py) on login; polled by the automation
LOGIN_FLAG = os.path.join(tempfile.gettempdir(), "cdsl_login_success.flag")

# --- web (CDAS Report Setup) automation ---
CDAS_HOME_PATH = r"C:\Users\vishwas\Desktop\CODE BASE\CDSL\Cdsl demo app\cdas_home.html"
WEB_MODULE_ID  = "RPT"     # value typed into Module ID
WEB_REPORT_ID  = "7420"    # value typed into Report ID

# shared with report_download_app.py so Report Download shows the SAME Module/Report ID
REPORT_PARAMS_FILE = os.path.join(tempfile.gettempdir(), "cdsl_report_params.json")

# the Report Download desktop app (same folder as cdas_home.html)
REPORT_DOWNLOAD_APP = os.path.join(os.path.dirname(CDAS_HOME_PATH), "report_download_app.py")

# --- app / automation ---
APP_TITLE          = "CDSLSecureapp"
VERIFY_PASSWORD    = "cdsl@123"     # Screen 1
WEB_PASSWORD       = "cdsl@123"     # Screen 3
PAUSE               = 1.0           # seconds between steps (raise to watch it)
MAX_CAPTCHA_TRIES   = 1             # automatic OCR attempts before asking a human
MANUAL_WAIT_SECONDS = 7200          # after OCR fails, wait this long for manual entry (2 hours)

# pre-filled, read-only fields on Screen 3 (skipped when locating editable boxes)
READONLY_VALUES    = ("VIBHANSHU456", "74200")

# --- telegram (from .env) ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID")