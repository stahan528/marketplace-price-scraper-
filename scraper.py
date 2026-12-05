"""The crawl loop: follow pagination and collect rows."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlparse

from .config import ScraperConfig
from .fetcher import FetchError
from .parser import parse_page

logger = logging.getLogger(__name__)


def scrape(
    config: ScraperConfig,
    fetch: Callable[[str], str],
    max_pages: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Scrape listing pages starting at config.start_url.

    `fetch` is any callable that takes a URL and returns HTML, which keeps the
    crawl loop easy to test without network access.
    """
    limit = max_pages if max_pages is not None else config.max_pages
    host = urlparse(config.start_url).netloc
    scraped_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    rows: List[Dict[str, Any]] = []
    seen_items = set()
    visited = set()
    url: Optional[str] = config.start_url

    while url and len(visited) < limit:
        if url in visited:
            logger.info("Already visited %s; stopping.", url)
            break
        if urlparse(url).netloc != host:
            logger.warning("Next page %s is on a different host; stopping.", url)
            break
        visited.add(url)

        logger.info("Fetching page %d: %s", len(visited), url)
        try:
            html = fetch(url)
        except FetchError as exc:
            if not rows:
                raise
            logger.warning("%s. Keeping the %d items collected so far.", exc, len(rows))
            break

        result = parse_page(html, config, url)
        logger.info("Found %d items on this page.", len(result.rows))
        for row in result.rows:
            key = row.get("url")
            if key is not None:
                if key in seen_items:
                    continue
                seen_items.add(key)
            row["scraped_at"] = scraped_at
            rows.append(row)
        url = result.next_url

    return rows
