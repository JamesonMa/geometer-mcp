"""Save and load figures as schema-v1 JSON.

The object list is written in construction order with stable ids and the id
counters, so replaying it rebuilds the same graph. Parameter ranges travel in
each object's ``params``.
"""

from __future__ import annotations

import json
from pathlib import Path

from .core import Figure


def dumps(figure: Figure, indent: int = 2) -> str:
    """Serialise a figure to JSON text deterministically."""
    return json.dumps(
        figure.to_json(), indent=indent, sort_keys=True, allow_nan=False
    )


def _reject_constant(value: str):
    raise ValueError(f"invalid JSON constant {value!r}")


def loads(text: str) -> Figure:
    """Rebuild a figure from JSON text and recompute every object."""
    return Figure.from_json(json.loads(text, parse_constant=_reject_constant))


def save(figure: Figure, path: str | Path) -> None:
    """Write a figure to a JSON file, creating parent folders if needed."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(dumps(figure))


def load(path: str | Path) -> Figure:
    """Read a figure from a JSON file."""
    return loads(Path(path).expanduser().read_text(encoding="utf-8"))
