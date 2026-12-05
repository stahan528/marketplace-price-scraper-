"""Write scraped rows to CSV or JSON."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Union

SUPPORTED_FORMATS = ("csv", "json")


def write_rows(
    rows: List[Dict[str, Any]],
    path: Union[str, Path],
    fmt: Optional[str] = None,
) -> Path:
    """Write rows to `path`. The format is taken from the file extension unless given."""
    target = Path(path)
    fmt = (fmt or target.suffix.lstrip(".")).lower()
    if fmt not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported output format '{fmt}'. Use one of: {', '.join(SUPPORTED_FORMATS)}."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "csv":
        _write_csv(rows, target)
    else:
        _write_json(rows, target)
    return target


def _columns(rows: Iterable[Dict[str, Any]]) -> List[str]:
    """Collect column names in first-seen order."""
    seen: Dict[str, None] = {}
    for row in rows:
        for key in row:
            seen.setdefault(key)
    return list(seen)


def _write_csv(rows: List[Dict[str, Any]], target: Path) -> None:
    with open(target, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=_columns(rows))
        writer.writeheader()
        writer.writerows(rows)


def _write_json(rows: List[Dict[str, Any]], target: Path) -> None:
    with open(target, "w", encoding="utf-8") as handle:
        json.dump(rows, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
