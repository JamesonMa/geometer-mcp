from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .errors import DuplicateOpError


@dataclass(frozen=True)
class OpSpec:
    name: str
    family: str
    params: list[tuple[str, str]]
    returns: str
    doc: str
    fn: Callable[[Any, dict], dict]
    defaults: dict = field(default_factory=dict)
    action: bool = False

    @property
    def deps(self) -> int:
        return sum(1 for _, ptype in self.params if ptype == "ref")


REGISTRY: dict[str, OpSpec] = {}


def op(
    name: str,
    family: str,
    params: list[tuple[str, str]],
    returns: str,
    doc: str = "",
    defaults: dict | None = None,
    action: bool = False,
):
    """Register an operation once; the MCP tool surface is generated from this.

    ``action=True`` marks an operation that mutates the figure instead of
    deriving a value from it. Action operations run once when called and are
    skipped during recompute, so they cannot feed back into themselves.
    """

    def decorator(fn: Callable[[Any, dict], dict]):
        if name in REGISTRY:
            raise DuplicateOpError(name)
        REGISTRY[name] = OpSpec(
            name, family, list(params), returns, doc, fn, dict(defaults or {}), action
        )
        return fn

    return decorator
