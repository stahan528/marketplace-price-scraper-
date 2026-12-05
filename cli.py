"""Command-line interface."""
from __future__ import annotations

import argparse
import logging
import sys
from typing import Optional, Sequence

from . import __version__
from .config import ConfigError, load_config
from .fetcher import FetchError, PoliteFetcher
from .scraper import scrape
from .storage import write_rows


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="price-scraper",
        description="Collect product prices from listing pages described in a YAML config.",
    )
    parser.add_argument("-c", "--config", required=True, help="path to the YAML config file")
    parser.add_argument(
        "-o",
        "--output",
        default="data/products.csv",
        help="output file; the extension (.csv or .json) selects the format (default: %(default)s)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="override max_pages from the config",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="show debug logging")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    try:
        config = load_config(args.config)
        fetcher = PoliteFetcher(
            user_agent=config.user_agent,
            delay_seconds=config.delay_seconds,
            timeout_seconds=config.timeout_seconds,
        )
        rows = scrape(config, fetcher.get, max_pages=args.max_pages)
        if not rows:
            print(
                "No items found. Check item_selector and the field selectors in your config.",
                file=sys.stderr,
            )
            return 1
        path = write_rows(rows, args.output)
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except FetchError as exc:
        print(f"Fetch error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(f"Saved {len(rows)} items to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
