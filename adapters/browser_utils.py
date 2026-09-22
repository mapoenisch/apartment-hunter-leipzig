from contextlib import contextmanager

from playwright.sync_api import sync_playwright

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


@contextmanager
def launch_page():
    """Startet einen headless Chromium-Browser und liefert eine einzelne Page.
    Wird von Adaptern genutzt, die JavaScript-Single-Page-Apps rendern müssen
    (LWB, Immowelt) - im Gegensatz zu den einfachen requests-basierten Adaptern
    (VLW eG, BGL), deren HTML bereits serverseitig gerendert ist."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(user_agent=USER_AGENT)
        try:
            yield page
        finally:
            browser.close()
