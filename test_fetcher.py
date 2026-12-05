import pytest
import requests

from price_scraper.fetcher import FetchError, PoliteFetcher, RobotsDisallowed

UA = "price-scraper/0.1 (+https://example.test)"


class FakeResponse:
    def __init__(self, status_code=200, text="", encoding="utf-8", headers=None):
        self.status_code = status_code
        self.text = text
        self.encoding = encoding
        self.headers = headers or {}
        self.apparent_encoding = "utf-8"

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")


class FakeSession:
    def __init__(self, responses):
        self.responses = responses
        self.headers = {}
        self.calls = []

    def get(self, url, timeout=None):
        self.calls.append(url)
        response = self.responses[url]
        if isinstance(response, Exception):
            raise response
        return response


def make_fetcher(responses, sleeps=None, clock_value=100.0):
    sleeps = sleeps if sleeps is not None else []
    session = FakeSession(responses)
    fetcher = PoliteFetcher(
        UA,
        delay_seconds=2.0,
        session=session,
        sleep=sleeps.append,
        clock=lambda: clock_value,
    )
    return fetcher, session


def test_get_returns_html_and_sets_user_agent():
    fetcher, session = make_fetcher(
        {
            "https://shop.test/robots.txt": FakeResponse(404),
            "https://shop.test/page": FakeResponse(200, "<html>ok</html>"),
        }
    )

    assert fetcher.get("https://shop.test/page") == "<html>ok</html>"
    assert session.headers["User-Agent"] == UA


def test_robots_disallow_blocks_the_request():
    robots = "User-agent: *\nDisallow: /private/\n"
    fetcher, session = make_fetcher(
        {
            "https://shop.test/robots.txt": FakeResponse(200, robots),
            "https://shop.test/private/page": FakeResponse(200, "secret"),
        }
    )

    with pytest.raises(RobotsDisallowed):
        fetcher.get("https://shop.test/private/page")
    assert "https://shop.test/private/page" not in session.calls


def test_robots_rules_for_our_agent_are_honoured():
    robots = "User-agent: price-scraper\nDisallow: /\n"
    fetcher, _ = make_fetcher({"https://shop.test/robots.txt": FakeResponse(200, robots)})

    assert fetcher.is_allowed("https://shop.test/anything") is False


def test_missing_robots_txt_allows_everything():
    fetcher, _ = make_fetcher({"https://shop.test/robots.txt": FakeResponse(404)})

    assert fetcher.is_allowed("https://shop.test/anything") is True


def test_server_error_on_robots_txt_is_treated_as_off_limits():
    fetcher, _ = make_fetcher({"https://shop.test/robots.txt": FakeResponse(503)})

    assert fetcher.is_allowed("https://shop.test/anything") is False


def test_network_error_on_robots_txt_raises_a_fetch_error():
    fetcher, _ = make_fetcher(
        {"https://shop.test/robots.txt": requests.ConnectionError("offline")}
    )

    with pytest.raises(FetchError, match="robots.txt"):
        fetcher.get("https://shop.test/page")


def test_robots_txt_is_fetched_once_per_site():
    fetcher, session = make_fetcher(
        {
            "https://shop.test/robots.txt": FakeResponse(404),
            "https://shop.test/a": FakeResponse(200, "a"),
            "https://shop.test/b": FakeResponse(200, "b"),
        }
    )

    fetcher.get("https://shop.test/a")
    fetcher.get("https://shop.test/b")

    assert session.calls.count("https://shop.test/robots.txt") == 1


def test_requests_are_spaced_by_the_configured_delay():
    sleeps = []
    fetcher, _ = make_fetcher(
        {
            "https://shop.test/robots.txt": FakeResponse(404),
            "https://shop.test/a": FakeResponse(200, "a"),
            "https://shop.test/b": FakeResponse(200, "b"),
        },
        sleeps=sleeps,
    )

    fetcher.get("https://shop.test/a")
    fetcher.get("https://shop.test/b")

    # robots.txt is the first request (no wait); the two pages each wait the full delay.
    assert sleeps == [2.0, 2.0]


def test_crawl_delay_from_robots_txt_wins_when_larger():
    sleeps = []
    robots = "User-agent: *\nCrawl-delay: 5\n"
    fetcher, _ = make_fetcher(
        {
            "https://shop.test/robots.txt": FakeResponse(200, robots),
            "https://shop.test/a": FakeResponse(200, "a"),
        },
        sleeps=sleeps,
    )

    fetcher.get("https://shop.test/a")

    # The robots.txt request is first (no wait); the page then waits the larger crawl delay.
    assert sleeps == [5.0]


def test_http_errors_become_fetch_errors():
    fetcher, _ = make_fetcher(
        {
            "https://shop.test/robots.txt": FakeResponse(404),
            "https://shop.test/missing": FakeResponse(404),
        }
    )

    with pytest.raises(FetchError):
        fetcher.get("https://shop.test/missing")


def test_encoding_is_guessed_when_the_server_does_not_declare_one():
    page = FakeResponse(200, "£10", encoding="ISO-8859-1", headers={"Content-Type": "text/html"})
    fetcher, _ = make_fetcher(
        {"https://shop.test/robots.txt": FakeResponse(404), "https://shop.test/p": page}
    )

    fetcher.get("https://shop.test/p")

    assert page.encoding == "utf-8"
