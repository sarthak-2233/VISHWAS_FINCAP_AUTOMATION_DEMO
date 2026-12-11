"""
Entry point for the CDSL mock-app automation.

RUN:  uv run automateapp.py   (with the app already open on Screen 1)

Needs these modules in the same folder:
  config.py  notifier.py  ui.py  screens.py  captcha.py

On captcha OCR failure it alerts you, then WAITS (up to MANUAL_WAIT_SECONDS,
default 2 hours) for you to type the captcha and click Login yourself; it
detects your success, continues, and logs it. It does not exit early.
"""
import time

from config import VERIFY_PASSWORD, WEB_PASSWORD, SCHEDULE_MINUTES
from ui import connect_app, main_window, save_shot, dump_control_tree
from notifier import send_telegram_alert
from screens import attempt_login


def main():
    app = None
    try:
        app = connect_app()

        if attempt_login(app, VERIFY_PASSWORD, WEB_PASSWORD):
            print("✅ Login Successful! — starting web automation...")
            import web_report

            run_no = 1
            while True:
                print(f"\n################  RUN {run_no}  —  {time.strftime('%Y-%m-%d %H:%M:%S')}  ################")
                try:
                    web_report.run(keep_open=False)   # close the browser after each run
                except Exception as e:
                    print(f"⚠️  Web automation error: {e}")
                    send_telegram_alert(f"🚨 Web automation error:\n{e}")

                if not SCHEDULE_MINUTES or SCHEDULE_MINUTES <= 0:
                    break   # run once

                print(f"\n⏰ Next run in {SCHEDULE_MINUTES} minute(s)...  (Ctrl+C to stop)")
                time.sleep(SCHEDULE_MINUTES * 60)
                run_no += 1
            return

        print("❌ Login failed (and manual entry did not complete in time).")
        shot = "login_failure.png"
        save_shot(main_window(app), shot)
        send_telegram_alert(
            "❌ Login FAILED on CDSLSecureapp (mock) — no automatic or manual login.",
            screenshot_path=shot,
        )

    except Exception as e:
        print("\n❌ AN ERROR OCCURRED:")
        print(e)
        shot = None
        if app:
            shot = "error_screenshot.png"
            save_shot(main_window(app), shot)
            dump_control_tree(app)
        send_telegram_alert(f"🚨 Script error:\n{e}", screenshot_path=shot)

    finally:
        print("Done — app left open so you can watch it.")



if __name__ == "__main__":
    main()