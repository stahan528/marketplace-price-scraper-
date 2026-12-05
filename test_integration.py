"""End-to-end test: real HTTP requests against a local server that serves the fixtures."""
import csv
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
import yaml

from conftest import FIXTURES, make_config_dict
from price_scraper.cli import main


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keep test output clean
        pass


@pytest.fixture
def server(monkeypatch):
    # Never route local test traffic through a proxy.
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.setenv(name, "127.0.0.1,localhost")
    handler = functools.partial(QuietHandler, directory=str(FIXTURES))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_cli_scrapes_a_local_site_end_to_end(server, tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        yaml.safe_dump(make_config_dict(f"{server}/listing_page1.html")), encoding="utf-8"
    )
    output = tmp_path / "result.csv"

    exit_code = main(["--config", str(config_path), "--output", str(output)])

    assert exit_code == 0
    with open(output, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 5
    assert rows[0]["title"] == "The Quiet Harbour"
    assert rows[0]["price"] == "51.77"
    assert rows[0]["currency"] == "£"
    assert rows[0]["url"] == f"{server}/item-one/index.html"


def test_cli_reports_bad_config(tmp_path, capsys):
    config_path = tmp_path / "bad.yaml"
    config_path.write_text("start_url: not-a-url\n", encoding="utf-8")

    exit_code = main(["--config", str(config_path)])

    assert exit_code == 2
    assert "Configuration error" in capsys.readouterr().err
