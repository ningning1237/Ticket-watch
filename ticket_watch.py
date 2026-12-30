import os
import random
import sys
import time
import urllib.request
import webbrowser
from datetime import datetime

from playwright.sync_api import sync_playwright

URL = "https://ntcam.fonticket.com/ticket/gMrO5ZjlNBXDzmkK?lang=zh_TW"
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
INTERVAL = 90


def log(msg):
    print(f"[{datetime.now():%m/%d %H:%M:%S}] {msg}", flush=True)


def check(browser):
    page = browser.new_page(locale="zh-TW")
    try:
        resp = page.goto(URL, wait_until="domcontentloaded", timeout=45000)
        if resp is None or not resp.ok:
            raise RuntimeError(f"網頁回應異常：{resp.status if resp else '無回應'}")
        page.wait_for_timeout(5000)
        text = page.inner_text("body")
        page.screenshot(path="last_check.png")
        if "雲在兩千米" not in text or "NT$" not in text:
            raise RuntimeError("頁面內容不如預期（可能是維護或排隊頁）")
        return "soldout" if "售完" in text else "available"
    finally:
        page.close()


def notify():
    log("發送通知：" + URL)
    print("\a" * 5)
    webbrowser.open(URL)
    if NTFY_TOPIC:
        req = urllib.request.Request(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data="《雲在兩千米》通知，快去看！".encode("utf-8"),
            headers={"Title": "Ticket alert", "Priority": "urgent", "Click": URL},
        )
        try:
            urllib.request.urlopen(req, timeout=15)
        except Exception as e:
            log(f"手機通知失敗：{e}")


def main():
    once = "--once" in sys.argv
    if "--test-notify" in sys.argv:
        notify()
        return
    last, errors = None, 0
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        while True:
            try:
                state = check(browser)
                errors = 0
                log("售完" if state == "soldout" else "有票")
                if state == "available" and last != "available":
                    notify()
                last = state
            except Exception as e:
                errors += 1
                log(f"檢查失敗（連續 {errors} 次）：{e}")
                if not browser.is_connected():
                    browser = p.chromium.launch(headless=True)
            if once:
                if errors:
                    sys.exit(1)
                break
            wait = INTERVAL * min(1 + errors, 5) + random.uniform(0, 15)
            time.sleep(wait)
        browser.close()


if __name__ == "__main__":
    main()
