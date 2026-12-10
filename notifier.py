"""Telegram alerting."""
import os
import requests

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


def send_telegram_alert(message: str, screenshot_path: str = None):
    """Send a text alert (and optional screenshot) to Telegram."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("⚠️  Telegram credentials missing.")
        return
    try:
        base = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
        requests.post(f"{base}/sendMessage",
                      data={"chat_id": TELEGRAM_CHAT_ID, "text": message}, timeout=10)
        if screenshot_path and os.path.exists(screenshot_path):
            with open(screenshot_path, "rb") as photo:
                requests.post(f"{base}/sendPhoto",
                              data={"chat_id": TELEGRAM_CHAT_ID, "caption": "Screenshot at failure"},
                              files={"photo": photo}, timeout=15)
        print("📨 Telegram alert sent.")
    except Exception as e:
        print(f"⚠️  Could not send Telegram alert: {e}")