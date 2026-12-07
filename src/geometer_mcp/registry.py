from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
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

    @property
    def deps(self) -> int:
        return sum(1 for _, ptype in self.params if ptype == "ref")


REGISTRY: dict[str, OpSpec] = {}


def op(name: str, family: str, params: list[tuple[str, str]], returns: str, doc: str = ""):
    """Register an operation once; the MCP tool surface is generated from this."""

    def decorator(fn: Callable[[Any, dict], dict]):
        if name in REGISTRY:
            raise DuplicateOpError(name)
        REGISTRY[name] = OpSpec(name, family, list(params), returns, doc, fn)
        return fn

    return decorator
