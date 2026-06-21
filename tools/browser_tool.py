import urllib.parse
from playwright.sync_api import sync_playwright
from typing import Dict, Any

class BrowserTool:
    """
    Playwright-based BrowserTool implemented as a singleton service.
    Reuses browser and page instances across sequential graph steps.
    """
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(BrowserTool, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self._initialized = True

    def _ensure_browser(self):
        """Ensures Playwright context and page are active."""
        if not self.playwright:
            self.playwright = sync_playwright().start()
        if not self.browser:
            self.browser = self.playwright.chromium.launch(headless=True)
            self.context = self.browser.new_context()
            self.page = self.context.new_page()

    def open_url(self, url: str) -> Dict[str, Any]:
        try:
            self._ensure_browser()
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            self.page.goto(url)
            return {
                "success": True,
                "url": self.page.url,
                "message": f"Successfully navigated to {self.page.url}"
            }
        except Exception as e:
            return {"success": False, "error": f"Failed to navigate to {url}: {str(e)}"}

    def search_google(self, query: str) -> Dict[str, Any]:
        try:
            self._ensure_browser()
            encoded_query = urllib.parse.quote(query)
            url = f"https://www.google.com/search?q={encoded_query}"
            self.page.goto(url)
            return {
                "success": True,
                "url": self.page.url,
                "message": f"Successfully searched Google for '{query}'"
            }
        except Exception as e:
            return {"success": False, "error": f"Failed Google search for '{query}': {str(e)}"}

    def extract_text(self) -> Dict[str, Any]:
        try:
            self._ensure_browser()
            text = self.page.locator("body").inner_text()
            return {
                "success": True,
                "text": text,
                "message": f"Successfully extracted {len(text)} characters of text."
            }
        except Exception as e:
            return {"success": False, "error": f"Failed to extract text: {str(e)}"}

    def close(self):
        """Gracefully releases resources."""
        if self.page:
            try:
                self.page.close()
            except Exception:
                pass
            self.page = None
        if self.context:
            try:
                self.context.close()
            except Exception:
                pass
            self.context = None
        if self.browser:
            try:
                self.browser.close()
            except Exception:
                pass
            self.browser = None
        if self.playwright:
            try:
                self.playwright.stop()
            except Exception:
                pass
            self.playwright = None
        self._initialized = False
