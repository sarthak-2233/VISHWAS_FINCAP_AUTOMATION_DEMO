import os
import time
import requests
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Load environment 
load_dotenv()

# Get credentials
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def send_telegram_alert(message: str, screenshot_path: str = None):
    """Send a text alert (and optional screenshot) to Telegram."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("⚠️  Telegram credentials missing. Skipping alert.")
        return

    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": message}, timeout=10)

        if screenshot_path and os.path.exists(screenshot_path):
            url_photo = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
            with open(screenshot_path, "rb") as photo:
                requests.post(
                    url_photo,
                    data={"chat_id": TELEGRAM_CHAT_ID, "caption": "Screenshot at failure"},
                    files={"photo": photo},
                    timeout=15,
                )
        print("📨 Telegram alert sent.")
    except Exception as e:
        print(f"⚠️  Could not send Telegram alert: {e}")

def attempt_login(driver, username: str, password: str) -> bool:
    """Fill in the form and return True if login succeeded."""
    WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "username"))
    ).send_keys(username)
    print("4. Typed username.")

    driver.find_element(By.ID, "password").send_keys(password)
    print("5. Typed password.")

    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    print("6. Clicked login.")

    print("7. Waiting for flash message...")
    flash = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, ".flash"))
    )
    print(f"   Flash: {flash.text.strip()}")

    return "You logged into a secure area!" in flash.text

driver = None
try:
    print("1. Starting the automated login process...")
    driver = webdriver.Chrome() 
    print("2. Browser opened successfully.")

    driver.get("https://the-internet.herokuapp.com/login")
    print("3. Navigated to the login page.")

    username = "tomsmith"
    password = "SuperSecretPassword!" # Try changing this to "WrongPassword!" to test the alert

    login_ok = attempt_login(driver, username, password)

    if login_ok:
        print("✅ Login Successful!")
    else:
        print("❌ Login failed. Sending alert to Telegram...")
        shot = "login_failure.png"
        driver.save_screenshot(shot)
        
        send_telegram_alert(
            f"❌ Login FAILED on the-internet.herokuapp.com/login\n"
            f"Username: {username}\n"
            f"Please provide a new password manually.",
            screenshot_path=shot,
        )

        # Manual password upload from console
        new_password = input("🔐 Enter the NEW password manually: ").strip()
        if new_password:
            print("🔄 Retrying login with the manually uploaded password...")
            driver.get("https://the-internet.herokuapp.com/login")
            login_ok = attempt_login(driver, username, new_password)

            if login_ok:
                print("✅ Login Successful with manual password!")
            else:
                print("❌ Login STILL failed with the manual password.")
                driver.save_screenshot("login_failure_retry.png")
                send_telegram_alert(
                    "❌ Retry with manually uploaded password also FAILED.",
                    screenshot_path="login_failure_retry.png",
                )
        else:
            print("ℹ️  No password entered — skipping retry.")

    input("Press Enter to close the browser...")

except Exception as e:
    print("\n❌ AN ERROR OCCURRED:")
    print(e)
    shot = None
    if driver:
        try:
            shot = "error_screenshot.png"
            driver.save_screenshot(shot)
        except Exception:
            pass
    send_telegram_alert(f"🚨 Script error on login page:\n{e}", screenshot_path=shot)

finally:
    if driver:
        driver.quit()