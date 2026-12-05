import csv
import json

import pytest

from price_scraper.storage import write_rows

ROWS = [
    {"title": "Café Stories", "price": 12.5, "currency": "£", "in_stock": True},
    {"title": "Plain Title", "price": 8.0, "currency": "£", "in_stock": False, "extra": "x"},
]


def test_write_csv_keeps_column_order_and_unicode(tmp_path):
    path = write_rows(ROWS, tmp_path / "out" / "items.csv")

    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == ["title", "price", "currency", "in_stock", "extra"]
        records = list(reader)

    assert records[0]["title"] == "Café Stories"
    assert records[1]["extra"] == "x"


def test_write_json_roundtrip(tmp_path):
    path = write_rows(ROWS, tmp_path / "items.json")

    assert json.loads(path.read_text(encoding="utf-8")) == ROWS


def test_format_can_be_forced(tmp_path):
    path = write_rows(ROWS, tmp_path / "items.dat", fmt="json")

    assert json.loads(path.read_text(encoding="utf-8")) == ROWS


def test_unsupported_format_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Unsupported"):
        write_rows(ROWS, tmp_path / "items.xml")
