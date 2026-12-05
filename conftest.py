from pathlib import Path

import pytest

from price_scraper.config import config_from_dict

FIXTURES = Path(__file__).parent / "fixtures"


def read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def make_config_dict(start_url: str = "https://shop.test/listing_page1.html") -> dict:
    """A config that matches the HTML fixtures."""
    return {
        "start_url": start_url,
        "item_selector": "article.product_pod",
        "next_page_selector": "li.next > a",
        "max_pages": 5,
        "delay_seconds": 0.5,
        "fields": {
            "title": {"selector": "h3 > a", "attr": "title"},
            "price": {"selector": "p.price_color", "type": "price"},
            "rating": {"selector": "p.star-rating", "attr": "class", "type": "rating_word"},
            "in_stock": {"selector": "p.availability", "type": "bool_contains", "contains": "in stock"},
            "url": {"selector": "h3 > a", "attr": "href", "type": "url"},
        },
    }


@pytest.fixture
def config():
    return config_from_dict(make_config_dict())


@pytest.fixture
def page1_html() -> str:
    return read_fixture("listing_page1.html")


@pytest.fixture
def page2_html() -> str:
    return read_fixture("listing_page2.html")
