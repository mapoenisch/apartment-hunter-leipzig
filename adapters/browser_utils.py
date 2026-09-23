from contextlib import contextmanager

from playwright.sync_api import sync_playwright

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


@contextmanager
def launch_page():
    """Startet einen headless Chromium-Browser und liefert eine einzelne Page.
    Wird von Adaptern genutzt, die JavaScript-Single-Page-Apps rendern müssen
    (LWB, Immowelt) - im Gegensatz zu den einfachen requests-basierten Adaptern
    (VLW eG, BGL), deren HTML bereits serverseitig gerendert ist.

    Erstellt explizit einen eigenen BrowserContext statt page.context zu
    verwenden - Playwright verweigert page.context.new_page() auf der von
    browser.new_page() direkt erzeugten Standard-Page ("Please use
    browser.new_context()"). Das brauchte ursprünglich Immowelts (inzwischen
    entfernte) Detailseiten-Navigation; bleibt als robusterer Startzustand
    erhalten, falls ein künftiger Adapter wieder zusätzliche Pages öffnet."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(user_agent=USER_AGENT)
        page = context.new_page()
        try:
            yield page
        finally:
            browser.close()
