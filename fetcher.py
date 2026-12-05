"""A polite HTTP fetcher: robots.txt aware, rate limited and with retries."""
from __future__ import annotations

import logging
import time
from typing import Callable, Dict, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


class FetchError(RuntimeError):
    """Raised when a page cannot be downloaded."""


class RobotsDisallowed(FetchError):
    """Raised when robots.txt does not allow fetching a URL."""


def build_session(user_agent: str) -> requests.Session:
    """Create a session that retries transient errors with exponential backoff."""
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    session.headers.update(
        {"User-Agent": user_agent, "Accept": "text/html,application/xhtml+xml"}
    )
    return session


def _origin(url: str) -> str:
    parts = urlparse(url)
    return f"{parts.scheme}://{parts.netloc}"


def _decode(response: requests.Response) -> str:
    """Return the body as text, guessing the encoding when the server does not declare one."""
    content_type = response.headers.get("Content-Type", "")
    declared = response.encoding
    if declared is None or (
        declared.lower() == "iso-8859-1" and "charset" not in content_type.lower()
    ):
        response.encoding = response.apparent_encoding or "utf-8"
    return response.text


class PoliteFetcher:
    """Downloads pages one at a time, honouring robots.txt and a minimum delay."""

    def __init__(
        self,
        user_agent: str,
        delay_seconds: float = 1.5,
        timeout_seconds: float = 15.0,
        session: Optional[requests.Session] = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.user_agent = user_agent
        self.delay_seconds = delay_seconds
        self.timeout_seconds = timeout_seconds
        self.session = session if session is not None else build_session(user_agent)
        if session is not None:
            self.session.headers.update({"User-Agent": user_agent})
        self._sleep = sleep
        self._clock = clock
        self._robots: Dict[str, RobotFileParser] = {}
        self._last_request_at: Optional[float] = None
        # robots.txt matches on the product token, e.g. "price-scraper" in "price-scraper/0.1".
        self._agent_token = user_agent.split("/")[0].strip() or "*"

    def get(self, url: str) -> str:
        """Download one page and return its HTML."""
        if not self.is_allowed(url):
            raise RobotsDisallowed(f"robots.txt does not allow fetching {url}")
        try:
            response = self._request(url)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise FetchError(f"Failed to fetch {url}: {exc}") from exc
        return _decode(response)

    def is_allowed(self, url: str) -> bool:
        """Check robots.txt (cached per site) for the given URL."""
        origin = _origin(url)
        if origin not in self._robots:
            self._robots[origin] = self._load_robots(origin)
        return self._robots[origin].can_fetch(self._agent_token, url)

    def _load_robots(self, origin: str) -> RobotFileParser:
        parser = RobotFileParser()
        robots_url = f"{origin}/robots.txt"
        try:
            response = self._request(robots_url)
        except requests.RequestException as exc:
            # Without robots.txt we cannot tell what is allowed, so do not crawl.
            raise FetchError(f"Could not read {robots_url}: {exc}") from exc

        if response.status_code == 200:
            parser.parse(response.text.splitlines())
        elif 400 <= response.status_code < 500:
            parser.allow_all = True  # no robots.txt means no restrictions
        else:
            parser.disallow_all = True  # server trouble: stay on the safe side
        return parser

    def _request(self, url: str) -> requests.Response:
        self._wait_for_turn(url)
        try:
            return self.session.get(url, timeout=self.timeout_seconds)
        finally:
            self._last_request_at = self._clock()

    def _wait_for_turn(self, url: str) -> None:
        delay = self.delay_seconds
        parser = self._robots.get(_origin(url))
        if parser is not None:
            crawl_delay = parser.crawl_delay(self._agent_token)
            if crawl_delay:
                delay = max(delay, float(crawl_delay))
        if self._last_request_at is not None:
            remaining = delay - (self._clock() - self._last_request_at)
            if remaining > 0:
                self._sleep(remaining)
