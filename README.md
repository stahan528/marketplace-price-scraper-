# marketplace-price-scraper

[![CI](https://github.com/YOUR-USERNAME/marketplace-price-scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR-USERNAME/marketplace-price-scraper/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A small, polite, **config-driven** scraper that collects product prices from
listing pages and saves them as CSV or JSON. You describe a site in a short YAML
file (CSS selectors only) and the tool does the rest: pagination, price parsing,
rate limiting and `robots.txt` checks.

It ships with a demo config for [books.toscrape.com](https://books.toscrape.com/),
a sandbox site built for practising web scraping.

## Features

- **No code per site.** A YAML file maps CSS selectors to output columns.
- **Smart price parsing.** Understands `£51.77`, `51,77 €`, `$1,299.99`, `1 299,00 ₽` and similar formats and returns a number plus a currency symbol.
- **Pagination.** Follows the "next page" link, stays on the same host, and stops on loops.
- **Polite by design.** Obeys `robots.txt` (including `Crawl-delay`), enforces a minimum delay between requests, retries transient errors with backoff, and identifies itself with a clear `User-Agent`.
- **Clean output.** CSV or JSON, UTF-8, with a UTC `scraped_at` timestamp on every row.
- **Tested.** Unit tests plus an end-to-end test that crawls a local server.

## Quick start

```bash
git clone https://github.com/YOUR-USERNAME/marketplace-price-scraper.git
cd marketplace-price-scraper

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .

price-scraper --config configs/books_toscrape.yaml --output data/books.csv
```

Example output (the demo site lists 20 books per page):

```text
12:00:01 INFO    Fetching page 1: https://books.toscrape.com/catalogue/page-1.html
12:00:03 INFO    Found 20 items on this page.
...
Saved 60 items to data/books.csv
```

Useful options:

```text
-c, --config PATH     YAML config file (required)
-o, --output PATH     output file; .csv or .json (default: data/products.csv)
    --max-pages N     override max_pages from the config
-v, --verbose         debug logging
```

You can also run it as a module: `python -m price_scraper --config ...`.

## Output format

| title               | price | currency | rating | in_stock | url                          | scraped_at                |
|---------------------|-------|----------|--------|----------|------------------------------|---------------------------|
| The Quiet Harbour   | 51.77 | £        | 3      | True     | https://shop.example/item-1  | 2026-01-01T12:00:00+00:00 |
| Lanterns at Dusk    | 15.95 | £        | 2      | True     | https://shop.example/item-2  | 2026-01-01T12:00:00+00:00 |

*(Illustrative rows. Column names come from your config.)*

## Writing a config

```yaml
start_url: "https://books.toscrape.com/catalogue/page-1.html"
item_selector: "article.product_pod"   # one element per product card
next_page_selector: "li.next > a"      # optional
max_pages: 3
delay_seconds: 1.5                     # minimum pause between requests (>= 0.5)
user_agent: "price-scraper/0.1 (+https://github.com/YOUR-USERNAME/marketplace-price-scraper)"

fields:
  title: { selector: "h3 > a", attr: "title" }
  price: { selector: "p.price_color", type: "price" }
  url:   { selector: "h3 > a", attr: "href", type: "url" }
```

### Top-level keys

| Key                  | Required | Default | Description                                           |
|----------------------|----------|---------|-------------------------------------------------------|
| `start_url`          | yes      |         | Absolute URL of the first listing page.               |
| `item_selector`      | yes      |         | CSS selector matching one element per product.        |
| `fields`             | yes      |         | Mapping of output column name to a field spec.        |
| `next_page_selector` | no       | none    | CSS selector of the "next page" link.                 |
| `max_pages`          | no       | `5`     | Maximum number of listing pages to fetch.             |
| `delay_seconds`      | no       | `1.5`   | Minimum pause between requests (must be at least 0.5).|
| `timeout_seconds`    | no       | `15`    | Per-request timeout.                                  |
| `user_agent`         | no       | built-in| Sent with every request. Include a contact URL.       |

### Field spec

| Key        | Description                                                              |
|------------|--------------------------------------------------------------------------|
| `selector` | CSS selector, evaluated inside one item.                                 |
| `attr`     | Read this attribute instead of the element's text (e.g. `href`, `class`).|
| `type`     | How to convert the value. See below. Default: `text`.                    |
| `contains` | Required for `bool_contains`: the text to look for (case-insensitive).   |

### Field types

| Type            | Result                                                                 |
|-----------------|------------------------------------------------------------------------|
| `text`          | Trimmed string.                                                        |
| `url`           | Absolute URL (relative links are resolved against the page URL).       |
| `price`         | Number in the column you named, plus the currency in `currency`.       |
| `int` / `float` | First number found in the text.                                        |
| `rating_word`   | `"star-rating Three"` becomes `3` (words `zero` to `five`).            |
| `bool_contains` | `True` when the text contains the `contains` string.                   |

If a field is named something other than `price`, its currency column is called `<name>_currency`.

## Responsible scraping

This tool is intended for sites you are allowed to scrape.

- Read the site's terms of service and `robots.txt` first. Many large marketplaces forbid automated access in their terms and offer an official API instead. Use the API when there is one.
- The scraper always checks `robots.txt` and has no switch to bypass it.
- Keep the delay generous and `max_pages` small. Do not use the tool to overload a server.
- Set a `user_agent` that tells the site owner who you are and how to reach you.
- Collect only the data you need and respect applicable privacy and copyright rules.

## Project layout

```text
.
├── configs/
│   └── books_toscrape.yaml     # demo config
├── src/price_scraper/
│   ├── cli.py                  # command-line interface
│   ├── config.py               # YAML loading and validation
│   ├── fetcher.py              # robots.txt, rate limiting, retries
│   ├── parser.py               # HTML -> rows, price parsing
│   ├── scraper.py              # pagination loop
│   └── storage.py              # CSV / JSON writers
├── tests/                      # unit and end-to-end tests
└── .github/workflows/ci.yml    # tests on Python 3.9 - 3.12
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

The crawl loop takes any `fetch(url) -> html` callable, so it can be tested
without network access. The end-to-end test starts a local HTTP server and runs
the real CLI against it.

## Ideas for next steps

- Store results in SQLite and keep a price history per product.
- Add an optional JavaScript-rendering fetcher for sites that need it.
- Notify (email, Telegram) when a price drops below a threshold.

## License

[MIT](LICENSE)
