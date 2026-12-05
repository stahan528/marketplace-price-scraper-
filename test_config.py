import pytest

from price_scraper.config import ConfigError, config_from_dict, load_config
from conftest import make_config_dict


def test_valid_config_is_parsed():
    config = config_from_dict(make_config_dict())

    assert config.start_url == "https://shop.test/listing_page1.html"
    assert set(config.fields) == {"title", "price", "rating", "in_stock", "url"}
    assert config.fields["price"].type == "price"
    assert config.max_pages == 5


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda c: c.pop("start_url"), "start_url"),
        (lambda c: c.update(start_url="shop.test/page"), "absolute http"),
        (lambda c: c.pop("item_selector"), "item_selector"),
        (lambda c: c.update(fields={}), "fields"),
        (lambda c: c.update(delay_seconds=0.1), "polite"),
        (lambda c: c.update(max_pages=0), "max_pages"),
        (lambda c: c.update(unknown_option=1), "Unknown config key"),
        (lambda c: c["fields"]["price"].update(type="money"), "invalid type"),
        (lambda c: c["fields"]["in_stock"].pop("contains"), "contains"),
        (lambda c: c["fields"]["title"].update(selecter="h3"), "unknown key"),
    ],
)
def test_invalid_configs_are_rejected(mutate, message):
    data = make_config_dict()
    mutate(data)

    with pytest.raises(ConfigError, match=message):
        config_from_dict(data)


def test_load_config_reads_the_demo_file():
    config = load_config("configs/books_toscrape.yaml")

    assert config.item_selector == "article.product_pod"
    assert config.fields["rating"].type == "rating_word"


def test_load_config_reports_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="Cannot read"):
        load_config(tmp_path / "missing.yaml")
