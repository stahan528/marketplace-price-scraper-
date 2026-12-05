"""HTML parsing: turn one listing page into structured rows."""
from __future__ import annotations

import re
from typing import Any, Dict, List, NamedTuple, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from .config import FieldSpec, ScraperConfig

RATING_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}

_NUMBER_RE = re.compile(r"\d[\d\s\u00a0.,]*\d|\d")
_CURRENCY_TOKEN_RE = re.compile(r"[^\w\s.,:;]{1,3}|[A-Z]{3}")


class PageResult(NamedTuple):
    """Everything extracted from a single listing page."""

    rows: List[Dict[str, Any]]
    next_url: Optional[str]


def parse_page(html: str, config: ScraperConfig, page_url: str) -> PageResult:
    """Extract all items and the next-page URL from a listing page."""
    soup = BeautifulSoup(html, "html.parser")

    rows: List[Dict[str, Any]] = []
    for item in soup.select(config.item_selector):
        row: Dict[str, Any] = {}
        for spec in config.fields.values():
            row.update(convert(_raw_value(item, spec), spec, page_url))
        if any(value not in (None, "") for value in row.values()):
            rows.append(row)

    return PageResult(rows=rows, next_url=_find_next_url(soup, config, page_url))


def _find_next_url(soup: BeautifulSoup, config: ScraperConfig, page_url: str) -> Optional[str]:
    if not config.next_page_selector:
        return None
    link = soup.select_one(config.next_page_selector)
    href = link.get("href") if link is not None else None
    return urljoin(page_url, href) if href else None


def _raw_value(item: Tag, spec: FieldSpec) -> Optional[str]:
    target = item.select_one(spec.selector)
    if target is None:
        return None
    if spec.attr:
        value = target.get(spec.attr)
        if isinstance(value, list):  # multi-valued attributes such as "class"
            value = " ".join(value)
        return value
    return target.get_text(" ", strip=True)


def convert(raw: Optional[str], spec: FieldSpec, base_url: str) -> Dict[str, Any]:
    """Convert a raw string into the value(s) described by the field type."""
    name = spec.name
    kind = spec.type

    if kind == "text":
        return {name: raw.strip() if raw else None}
    if kind == "url":
        return {name: urljoin(base_url, raw.strip()) if raw else None}
    if kind == "price":
        parsed = parse_price(raw or "")
        currency_key = "currency" if name == "price" else f"{name}_currency"
        if parsed is None:
            return {name: None, currency_key: None}
        return {name: parsed["price"], currency_key: parsed["currency"]}
    if kind == "int":
        return {name: _first_number(raw, lambda text: int(float(text)))}
    if kind == "float":
        return {name: _first_number(raw, float)}
    if kind == "rating_word":
        tokens = (raw or "").lower().split()
        return {name: next((RATING_WORDS[t] for t in tokens if t in RATING_WORDS), None)}
    if kind == "bool_contains":
        return {name: bool(raw) and (spec.contains or "").lower() in raw.lower()}
    raise ValueError(f"Unsupported field type: {kind}")


def parse_price(raw: str) -> Optional[Dict[str, Any]]:
    """Parse strings such as '£51.77', '51,77 €' or '1 299,00 ₽'.

    Returns {"price": float, "currency": str} or None when no number is found.
    """
    if not raw:
        return None
    match = _NUMBER_RE.search(raw)
    if match is None:
        return None
    value = _normalize_number(match.group(0))
    if value is None:
        return None
    around = f"{raw[:match.start()]} {raw[match.end():]}".split()
    currency = next((token for token in around if _CURRENCY_TOKEN_RE.fullmatch(token)), "")
    return {"price": value, "currency": currency}


def _normalize_number(text: str) -> Optional[float]:
    cleaned = re.sub(r"[\s\u00a0]", "", text)
    last_dot = cleaned.rfind(".")
    last_comma = cleaned.rfind(",")

    if last_dot != -1 and last_comma != -1:
        # Both separators present: the right-most one is the decimal separator.
        decimal_sep = "." if last_dot > last_comma else ","
        thousands_sep = "," if decimal_sep == "." else "."
        cleaned = cleaned.replace(thousands_sep, "").replace(decimal_sep, ".")
    elif last_dot != -1 or last_comma != -1:
        sep = "," if last_comma != -1 else "."
        parts = cleaned.split(sep)
        if len(parts) > 2:
            cleaned = "".join(parts)  # "1,299,000" -> thousands separators only
        elif len(parts[1]) == 3 and parts[0] not in ("", "0"):
            cleaned = "".join(parts)  # "1,299" -> 1299
        else:
            cleaned = f"{parts[0]}.{parts[1]}"  # "51,77" or "0.125" -> decimal

    try:
        return float(cleaned)
    except ValueError:
        return None


def _first_number(raw: Optional[str], cast: Any) -> Any:
    match = re.search(r"-?\d+(?:[.,]\d+)?", raw or "")
    if match is None:
        return None
    try:
        return cast(match.group(0).replace(",", "."))
    except ValueError:
        return None
