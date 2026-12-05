import pytest

from price_scraper.fetcher import FetchError
from price_scraper.scraper import scrape

PAGE1 = "https://shop.test/listing_page1.html"
PAGE2 = "https://shop.test/listing_page2.html"


def test_scrape_follows_pagination(config, page1_html, page2_html):
    pages = {PAGE1: page1_html, PAGE2: page2_html}

    rows = scrape(config, pages.__getitem__)

    assert [row["title"] for row in rows] == [
        "The Quiet Harbour",
        "Notes on a Distant Hill",
        "Maps of Imaginary Rivers",
        "A Field Guide to Clouds",
        "Lanterns at Dusk",
    ]
    assert len({row["scraped_at"] for row in rows}) == 1


def test_scrape_respects_max_pages(config, page1_html, page2_html):
    pages = {PAGE1: page1_html, PAGE2: page2_html}

    rows = scrape(config, pages.__getitem__, max_pages=1)

    assert len(rows) == 3


def test_scrape_stops_on_pagination_loops(config, page1_html):
    looping = page1_html.replace("listing_page2.html", "listing_page1.html")
    calls = []

    def fetch(url):
        calls.append(url)
        return looping

    rows = scrape(config, fetch)

    assert calls == [PAGE1]
    assert len(rows) == 3


def test_scrape_does_not_leave_the_start_host(config, page1_html):
    elsewhere = page1_html.replace("listing_page2.html", "https://other.test/page-2.html")
    calls = []

    def fetch(url):
        calls.append(url)
        return elsewhere

    scrape(config, fetch)

    assert calls == [PAGE1]


def test_scrape_removes_duplicate_items(config, page1_html):
    pages = {PAGE1: page1_html, PAGE2: page1_html.replace("listing_page2.html", "")}

    rows = scrape(config, pages.__getitem__)

    assert len(rows) == 3


def test_scrape_keeps_partial_results_when_a_later_page_fails(config, page1_html):
    def fetch(url):
        if url == PAGE1:
            return page1_html
        raise FetchError("boom")

    rows = scrape(config, fetch)

    assert len(rows) == 3


def test_scrape_raises_when_the_first_page_fails(config):
    def fetch(url):
        raise FetchError("boom")

    with pytest.raises(FetchError):
        scrape(config, fetch)
