"""One polite HTTP client per store: robots.txt respected, one request at a time, a pause between them."""

import gzip
import time
from collections.abc import Callable
from dataclasses import dataclass
from types import TracebackType
from typing import Self
from urllib.robotparser import RobotFileParser

import httpx

from price_witness.diagnose import Diagnosis, diagnose
from price_witness.models import Verdict

USER_AGENT = "Mozilla/5.0 (compatible; price-witness/0.1)"
PAUSE = 3.0


class RobotsDenied(Exception):
    """robots.txt does not allow this address, or could not be read."""


@dataclass(frozen=True)
class Page:
    status: int | None
    text: str
    diagnosis: Diagnosis


class Client:
    def __init__(
        self,
        host: str,
        pause: float = PAUSE,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.host, self.pause, self._sleep = host, pause, sleep
        self._http = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=20, follow_redirects=True, transport=transport
        )
        self._robots: RobotFileParser | None = None
        self._last: float | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, a: type[BaseException] | None, b: BaseException | None, c: TracebackType | None) -> None:
        self._http.close()

    def _request(self, url: str) -> httpx.Response:
        if self._last is not None:
            self._sleep(max(0.0, self._last + self.pause - time.monotonic()))
        try:
            return self._http.get(url)
        finally:
            self._last = time.monotonic()

    def _allowed(self, url: str) -> bool:
        if self._robots is None:
            self._read_robots(self._request(f"https://{self.host}/robots.txt"))
        assert self._robots is not None
        return self._robots.can_fetch(USER_AGENT, url)

    def _read_robots(self, response: httpx.Response) -> None:
        if response.status_code != 200 or "user-agent" not in response.text.lower():
            raise RobotsDenied(f"{self.host}: robots.txt not readable (status {response.status_code})")
        robots = RobotFileParser()
        robots.parse(response.text.splitlines())
        self._robots = robots
        self.pause = max(self.pause, float(robots.crawl_delay(USER_AGENT) or 0))

    def page(self, url: str) -> Page:
        try:
            if not self._allowed(url):
                raise RobotsDenied(url)
            response = self._request(url)
        except httpx.HTTPError as error:
            return Page(None, "", Diagnosis(Verdict.FETCH_ERROR, evidence=type(error).__name__))
        return self._diagnosed(response)

    @staticmethod
    def _diagnosed(response: httpx.Response) -> Page:
        cookies = {c.split("=")[0] for r in [*response.history, response] for c in r.headers.get_list("set-cookie")}
        result = diagnose(response.status_code, response.headers, cookies, response.text)
        return Page(response.status_code, response.text, result)

    def front(self) -> tuple[str, Page]:
        """Which address answered, and how: robots.txt when it was refused, else the store's front page."""
        robots = f"https://{self.host}/robots.txt"
        try:
            response = self._request(robots)
        except httpx.HTTPError as error:
            return robots, Page(None, "", Diagnosis(Verdict.FETCH_ERROR, evidence=type(error).__name__))
        first = self._diagnosed(response)
        if first.diagnosis.verdict in (Verdict.BLOCKED, Verdict.CHALLENGE):
            return robots, first
        try:
            self._read_robots(response)
            return f"https://{self.host}/", self.page(f"https://{self.host}/")
        except RobotsDenied as error:
            return robots, Page(first.status, "", Diagnosis(Verdict.FETCH_ERROR, evidence=str(error)))

    def sitemap(self, url: str) -> str:
        """The sitemap's XML. The address comes from robots.txt or from the store's own index."""
        response = self._request(url)
        response.raise_for_status()
        content = response.content
        return (gzip.decompress(content) if content[:2] == b"\x1f\x8b" else content).decode("utf-8")
