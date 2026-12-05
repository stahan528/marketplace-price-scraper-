"""Configuration loading and validation."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Union
from urllib.parse import urlparse

import yaml

DEFAULT_USER_AGENT = (
    "price-scraper/0.1 (+https://github.com/YOUR-USERNAME/marketplace-price-scraper)"
)
VALID_TYPES = ("text", "url", "price", "int", "float", "rating_word", "bool_contains")
MIN_DELAY_SECONDS = 0.5

_TOP_LEVEL_KEYS = {
    "start_url",
    "item_selector",
    "fields",
    "next_page_selector",
    "max_pages",
    "delay_seconds",
    "timeout_seconds",
    "user_agent",
}
_FIELD_KEYS = {"selector", "attr", "type", "contains"}


class ConfigError(ValueError):
    """Raised when the scraper configuration is invalid."""


@dataclass(frozen=True)
class FieldSpec:
    """How to extract one value from a single listing item."""

    name: str
    selector: str
    attr: Optional[str] = None
    type: str = "text"
    contains: Optional[str] = None


@dataclass(frozen=True)
class ScraperConfig:
    """Validated scraper settings."""

    start_url: str
    item_selector: str
    fields: Dict[str, FieldSpec]
    next_page_selector: Optional[str] = None
    max_pages: int = 5
    delay_seconds: float = 1.5
    timeout_seconds: float = 15.0
    user_agent: str = DEFAULT_USER_AGENT


def load_config(path: Union[str, Path]) -> ScraperConfig:
    """Read a YAML file and return a validated configuration."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except OSError as exc:
        raise ConfigError(f"Cannot read config file {path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(f"Config file {path} is not valid YAML: {exc}") from exc
    return config_from_dict(data)


def config_from_dict(data: Any) -> ScraperConfig:
    """Validate a plain dictionary and build a ScraperConfig from it."""
    if not isinstance(data, dict):
        raise ConfigError("The configuration must be a mapping of keys to values.")

    unknown = set(data) - _TOP_LEVEL_KEYS
    if unknown:
        raise ConfigError(f"Unknown config key(s): {', '.join(sorted(map(str, unknown)))}")

    start_url = _require_str(data, "start_url")
    parsed = urlparse(start_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ConfigError("start_url must be an absolute http(s) URL.")

    raw_fields = data.get("fields")
    if not isinstance(raw_fields, dict) or not raw_fields:
        raise ConfigError("fields must be a non-empty mapping of field name -> field spec.")

    next_selector = data.get("next_page_selector")
    if next_selector is not None and not isinstance(next_selector, str):
        raise ConfigError("next_page_selector must be a string.")

    delay = _number(data, "delay_seconds", 1.5, float)
    if delay < MIN_DELAY_SECONDS:
        raise ConfigError(
            f"delay_seconds must be at least {MIN_DELAY_SECONDS} to keep the scraper polite."
        )
    timeout = _number(data, "timeout_seconds", 15.0, float)
    if timeout <= 0:
        raise ConfigError("timeout_seconds must be greater than zero.")
    max_pages = _number(data, "max_pages", 5, int)
    if max_pages < 1:
        raise ConfigError("max_pages must be at least 1.")

    user_agent = data.get("user_agent", DEFAULT_USER_AGENT)
    if not isinstance(user_agent, str) or not user_agent.strip():
        raise ConfigError("user_agent must be a non-empty string.")

    return ScraperConfig(
        start_url=start_url,
        item_selector=_require_str(data, "item_selector"),
        fields={name: _parse_field(str(name), spec) for name, spec in raw_fields.items()},
        next_page_selector=next_selector,
        max_pages=max_pages,
        delay_seconds=delay,
        timeout_seconds=timeout,
        user_agent=user_agent.strip(),
    )


def _require_str(data: Dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key} is required and must be a non-empty string.")
    return value.strip()


def _number(data: Dict[str, Any], key: str, default: Any, cast: Any) -> Any:
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{key} must be a number.")
    return cast(value)


def _parse_field(name: str, spec: Any) -> FieldSpec:
    if not isinstance(spec, dict):
        raise ConfigError(f"Field '{name}' must be a mapping with at least a 'selector'.")
    unknown = set(spec) - _FIELD_KEYS
    if unknown:
        raise ConfigError(f"Field '{name}' has unknown key(s): {', '.join(sorted(map(str, unknown)))}")

    selector = spec.get("selector")
    if not isinstance(selector, str) or not selector.strip():
        raise ConfigError(f"Field '{name}' needs a non-empty 'selector'.")

    field_type = spec.get("type", "text")
    if field_type not in VALID_TYPES:
        raise ConfigError(
            f"Field '{name}' has invalid type '{field_type}'. Valid types: {', '.join(VALID_TYPES)}."
        )

    contains = spec.get("contains")
    if field_type == "bool_contains" and not (isinstance(contains, str) and contains):
        raise ConfigError(f"Field '{name}' uses type 'bool_contains' and needs a 'contains' string.")

    attr = spec.get("attr")
    if attr is not None and not isinstance(attr, str):
        raise ConfigError(f"Field '{name}': 'attr' must be a string.")

    return FieldSpec(
        name=name,
        selector=selector.strip(),
        attr=attr,
        type=field_type,
        contains=contains,
    )
