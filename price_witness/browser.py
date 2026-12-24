"""Alternative fetchers for stores that block simple HTTP requests.

Three backends, strongest first:

1. **BrowserClient** — Playwright (Chromium) with stealth patches.  Executes JavaScript,
   solves simple challenges, and has a real browser fingerprint.  Needs ``playwright``
   and ``playwright-stealth`` (``pip install playwright playwright-stealth &&
   python -m playwright install chromium``).

2. **CurlClient** — ``curl_cffi`` with Chrome's TLS/HTTP2 fingerprint.  No JavaScript,
   but the TLS handshake looks identical to a real browser.  Needs ``pip install curl_cffi``.

3. **httpx** (the existing :class:`~price_witness.fetch.Client`).

Both accept a rotating proxy list::

    with BrowserClient("www.example.com", proxies=["http://user:pass@proxy1:8080"]) as c:
        result = c.page("https://www.example.com/product/123")

    result = CurlClient.fetch("https://www.example.com/product/123", proxy="http://proxy:8080")

For stores behind DataDome, Kasada or Cloudflare Enterprise, a **residential proxy**
is needed alongside the browser — datacenter IPs are blocked by reputation alone.
"""

import itertools
import time
from collections.abc import Callable, Sequence
from types import TracebackType
from typing import Any, Self

from price_witness.diagnose import Diagnosis, diagnose
from price_witness.fetch import PAUSE, Page
from price_witness.models import Verdict


class BrowserClient:
    """Playwright + stealth patches.  Each request gets a fresh context (clean cookies)."""

    def __init__(
        self,
        host: str,
        pause: float = PAUSE,
        proxies: Sequence[str] = (),
        headless: bool = True,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.host = host
        self.pause = pause
        self._sleep = sleep
        self._proxies = itertools.cycle(proxies) if proxies else None
        self._headless = headless
        self._last: float | None = None
        self._pw: Any = None
        self._browser: Any = None
        self._stealth: Any = None

    def __enter__(self) -> Self:
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self._headless)
        try:
            from playwright_stealth import Stealth

            self._stealth = Stealth(navigator_languages_override=("pt-BR", "pt"))
        except ImportError:
            self._stealth = None
        return self

    def __exit__(self, a: type[BaseException] | None, b: BaseException | None, c: TracebackType | None) -> None:
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()

    def _wait_pause(self) -> None:
        if self._last is not None:
            self._sleep(max(0.0, self._last + self.pause - time.monotonic()))

    def _new_context(self) -> Any:
        proxy = {"server": next(self._proxies)} if self._proxies else None
        ctx = self._browser.new_context(
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            proxy=proxy,
        )
        if self._stealth:
            self._stealth.apply_stealth_sync(ctx)
        return ctx

    def page(self, url: str, wait_until: str = "networkidle", timeout: int = 30_000) -> Page:
        self._wait_pause()
        ctx = None
        try:
            ctx = self._new_context()
            pw_page = ctx.new_page()
            response = pw_page.goto(url, wait_until=wait_until, timeout=timeout)
            status = response.status if response else None
            html = pw_page.content()
            headers: dict[str, str] = dict(response.headers) if response else {}
            cookies = {c["name"] for c in ctx.cookies()}
            pw_page.close()
        except Exception as error:
            return Page(None, "", Diagnosis(Verdict.FETCH_ERROR, evidence=type(error).__name__))
        finally:
            if ctx:
                ctx.close()
            self._last = time.monotonic()

        return Page(status, html, diagnose(status or 0, headers, cookies, html))


class CurlClient:
    """Single-request fetcher using curl_cffi with Chrome's TLS fingerprint."""

    @staticmethod
    def fetch(url: str, proxy: str | None = None, timeout: int = 20) -> Page:
        try:
            from curl_cffi import requests as curl_requests

            r = curl_requests.get(
                url, impersonate="chrome", timeout=timeout, proxies={"https": proxy} if proxy else None
            )
            status = r.status_code
            html = r.text
            headers = {k: v or "" for k, v in r.headers.items()}
            cookies = set(r.cookies.keys())
        except Exception as error:
            return Page(None, "", Diagnosis(Verdict.FETCH_ERROR, evidence=type(error).__name__))

        return Page(status, html, diagnose(status, headers, cookies, html))
