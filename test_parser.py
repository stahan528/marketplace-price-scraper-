import pytest

from price_scraper.parser import parse_page, parse_price


@pytest.mark.parametrize(
    "raw, price, currency",
    [
        ("£51.77", 51.77, "£"),
        ("51,77 €", 51.77, "€"),
        ("$1,299.99", 1299.99, "$"),
        ("1.299,99 €", 1299.99, "€"),
        ("1 299,00 ₽", 1299.0, "₽"),
        ("USD 1,299.99", 1299.99, "USD"),
        ("Price: £0.125", 0.125, "£"),
        ("£1,299", 1299.0, "£"),
        ("£1,299,000", 1299000.0, "£"),
        ("42", 42.0, ""),
    ],
)
def test_parse_price(raw, price, currency):
    assert parse_price(raw) == {"price": price, "currency": currency}


@pytest.mark.parametrize("raw", ["", "free", "Contact us"])
def test_parse_price_returns_none_without_a_number(raw):
    assert parse_price(raw) is None


def test_parse_page_extracts_all_fields(config, page1_html):
    result = parse_page(page1_html, config, "https://shop.test/listing_page1.html")

    assert len(result.rows) == 3
    first = result.rows[0]
    assert first == {
        "title": "The Quiet Harbour",
        "price": 51.77,
        "currency": "£",
        "rating": 3,
        "in_stock": True,
        "url": "https://shop.test/item-one/index.html",
    }


def test_parse_page_handles_thousands_and_out_of_stock(config, page1_html):
    rows = parse_page(page1_html, config, "https://shop.test/listing_page1.html").rows

    assert rows[1]["price"] == 1053.74
    assert rows[2]["in_stock"] is False


def test_parse_page_resolves_next_url(config, page1_html, page2_html):
    first = parse_page(page1_html, config, "https://shop.test/listing_page1.html")
    last = parse_page(page2_html, config, "https://shop.test/listing_page2.html")

    assert first.next_url == "https://shop.test/listing_page2.html"
    assert last.next_url is None


def test_parse_page_returns_nothing_for_unrelated_html(config):
    result = parse_page("<html><body><p>Nothing here</p></body></html>", config, "https://shop.test/")

    assert result.rows == []
    assert result.next_url is None
