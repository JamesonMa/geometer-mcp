from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, field
from typing import ClassVar

from .errors import (
    DegenerateError,
    DuplicateLabelError,
    DuplicateObjectError,
    UnknownObjectError,
    UnknownOpError,
)
from .registry import REGISTRY


def _check_finite(value, error_cls, where: str = "value") -> None:
    """Reject non-finite numbers anywhere inside a state or argument value."""
    if value is None or isinstance(value, (bool, str, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise error_cls(f"{where} must be finite, got {value!r}")
        return
    if isinstance(value, complex):
        raise error_cls(f"{where} must be a real number")
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _check_finite(item, error_cls, f"{where}[{index}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            _check_finite(item, error_cls, f"{where}.{key}")


@dataclass
class Obj:
    id: str
    kind: str
    op: str = ""
    label: str | None = None
    params: dict = field(default_factory=dict)
    state: dict = field(default_factory=dict)

    @property
    def deps(self) -> tuple[str, ...]:
        spec = REGISTRY.get(self.op)
        if spec is None:
            return ()
        out: list[str] = []
        for p, ptype in spec.params:
            if p not in self.params:
                continue
            if ptype == "ref":
                out.append(self.params[p])
            elif ptype == "pointlist":
                out.extend(self.params[p])
        return tuple(out)


class Figure:
    """A directed acyclic graph of geometric objects, recomputed topologically."""

    PREFIX: ClassVar[dict[str, str]] = {
        "free_point": "p",
        "point": "p",
        "point_on_line": "p",
        "point_on_circle": "p",
        "line": "l",
        "segment": "l",
        "ray": "l",
        "vector": "l",
        "circle": "c",
        "arc": "c",
        "polygon": "g",
        "conic": "k",
        "locus": "u",
        "point_list": "q",
    }

    def __init__(self) -> None:
        self.objs: dict[str, Obj] = {}
        self._counters: dict[str, int] = {}
        self._undo: list[dict] = []
        self._redo: list[dict] = []
        self.macros: dict[str, dict] = {}

    # ---- ids and lookup -------------------------------------------------

    def new_id(self, kind: str) -> str:
        prefix = self.PREFIX.get(kind, kind[:1] or "o")
        n = self._counters.get(prefix, 0)
        while f"{prefix}{n}" in self.objs:
            n += 1
        self._counters[prefix] = n + 1
        return f"{prefix}{n}"

    def resolve(self, ref: str | Obj) -> Obj:
        if isinstance(ref, Obj):
            return ref
        if not isinstance(ref, str) or not ref:
            raise UnknownObjectError(ref)
        obj = self.objs.get(ref)
        if obj is not None:
            return obj
        for candidate in self.objs.values():
            if candidate.label == ref:
                return candidate
        raise UnknownObjectError(ref)

    # ---- mutation -------------------------------------------------------

    def add(self, obj: Obj) -> Obj:
        if obj.id in self.objs:
            raise DuplicateObjectError(obj.id)
        if obj.label is not None:
            for other in self.objs.values():
                if other.label == obj.label:
                    raise DuplicateLabelError(obj.label)
        self._snapshot()
        self.objs[obj.id] = obj
        return obj

    def set_label(self, ref: str, label: str) -> None:
        obj = self.resolve(ref)
        for other in self.objs.values():
            if other is not obj and other.label == label:
                raise DuplicateLabelError(label)
        self._snapshot()
        obj.label = label

    def call(self, op_name: str, args: dict) -> Obj:
        spec = REGISTRY.get(op_name)
        if spec is None:
            raise UnknownOpError(op_name)
        declared = {pname for pname, _ in spec.params}
        allowed = declared | {"range"}
        unknown = [key for key in args if key not in allowed]
        if unknown:
            raise TypeError(f"unknown parameter {unknown[0]!r} for {op_name}")
        for pname, ptype in spec.params:
            if pname not in args and pname not in spec.defaults:
                if ptype == "ref":
                    raise UnknownObjectError(f"missing required reference {pname!r}")
                raise KeyError(pname)
        normalized = {**spec.defaults, **args}
        for pname, ptype in spec.params:
            if pname not in normalized:
                continue
            value = normalized[pname]
            if ptype == "ref":
                if not isinstance(value, (str, Obj)) or value == "":
                    raise UnknownObjectError(value)
                normalized[pname] = self.resolve(value).id
            elif ptype == "pointlist":
                if not isinstance(value, (list, tuple)):
                    raise TypeError(
                        f"parameter {pname!r} must be a list of references"
                    )
                resolved_ids = []
                for item in value:
                    if not isinstance(item, (str, Obj)) or item == "":
                        raise UnknownObjectError(item)
                    resolved_ids.append(self.resolve(item).id)
                normalized[pname] = resolved_ids
            elif ptype in ("number", "integer"):
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise TypeError(f"parameter {pname!r} must be a number")
                try:
                    as_float = float(value)
                except OverflowError as exc:
                    raise ValueError(
                        f"parameter {pname!r} is too large"
                    ) from exc
                if not math.isfinite(as_float):
                    raise ValueError(f"parameter {pname!r} must be finite")
            else:
                _check_finite(value, ValueError, f"parameter {pname!r}")

        if spec.action:
            # an action mutates the figure and returns the object it affected
            resolved = {}
            for pname, ptype in spec.params:
                value = normalized.get(pname, spec.defaults.get(pname))
                if ptype == "ref":
                    resolved[pname] = self.resolve(value)
                elif ptype == "pointlist":
                    resolved[pname] = [self.resolve(v) for v in value]
                else:
                    resolved[pname] = value
            return spec.fn(self, resolved)

        returns = spec.returns
        if returns == "source":
            # transforms inherit the kind of the object they transform
            returns = self.resolve(normalized["obj"]).kind
        counters_before = dict(self._counters)
        obj = Obj(id=self.new_id(returns), kind=returns, op=op_name, params=normalized)
        self._snapshot()
        self.objs[obj.id] = obj
        try:
            self.compute()
        except Exception:
            # a failed construction is a no-op: remove the half-built object
            # and roll back the snapshot, so the figure stays usable
            self.objs.pop(obj.id, None)
            if self._undo:
                self._undo.pop()
            self._counters = counters_before
            raise
        return obj

    def set_params(self, ref: str, values: dict) -> Obj:
        """Change a parameter object's values, undoably, and recompute."""
        obj = self.resolve(ref)
        before = dict(obj.params)
        self._snapshot()
        obj.params.update(values)
        try:
            self.compute()
        except Exception:
            obj.params.clear()
            obj.params.update(before)
            if self._undo:
                self._undo.pop()
            self.compute()
            raise
        return obj

    def delete(self, ref: str) -> None:
        obj = self.resolve(ref)
        self._snapshot()
        doomed = {obj.id}
        changed = True
        while changed:
            changed = False
            for oid, candidate in self.objs.items():
                if oid not in doomed and any(dep in doomed for dep in candidate.deps):
                    doomed.add(oid)
                    changed = True
        for oid in doomed:
            self.objs.pop(oid, None)
        self.compute()

    def clear(self) -> None:
        self._snapshot()
        self.objs.clear()
        self._counters.clear()

    # ---- recompute ------------------------------------------------------

    def compute(self) -> None:
        for oid in self._topo_order():
            obj = self.objs[oid]
            spec = REGISTRY.get(obj.op)
            if spec is None:
                obj.state = dict(obj.params)
                continue
            resolved = {}
            for pname, ptype in spec.params:
                if pname in obj.params:
                    value = obj.params[pname]
                elif pname in spec.defaults:
                    value = spec.defaults[pname]
                else:
                    if ptype == "ref":
                        raise UnknownObjectError(f"missing required reference {pname!r}")
                    raise KeyError(pname)
                if ptype == "ref":
                    if not isinstance(value, (str, Obj)) or value == "":
                        raise UnknownObjectError(value)
                    resolved[pname] = self.resolve(value)
                elif ptype == "pointlist":
                    if not isinstance(value, (list, tuple)):
                        raise TypeError(
                            f"parameter {pname!r} must be a list of references"
                        )
                    resolved[pname] = [self.resolve(v) for v in value]
                else:
                    resolved[pname] = value
            state = spec.fn(self, resolved)
            _check_finite(state, DegenerateError, f"{obj.id}.state")
            obj.state = state

    def _topo_order(self) -> list[str]:
        indegree = {oid: 0 for oid in self.objs}
        dependents: dict[str, list[str]] = {oid: [] for oid in self.objs}
        for oid, obj in self.objs.items():
            for dep in obj.deps:
                if dep not in self.objs:
                    raise UnknownObjectError(dep)
                indegree[oid] += 1
                dependents[dep].append(oid)

        queue = [oid for oid, n in indegree.items() if n == 0]
        order: list[str] = []
        while queue:
            oid = queue.pop(0)
            order.append(oid)
            for nxt in dependents[oid]:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)
        if len(order) != len(self.objs):
            raise DegenerateError("dependency cycle")
        return order

    # ---- inspection -----------------------------------------------------

    def list_objects(self) -> list[dict]:
        return [
            {"id": obj.id, "kind": obj.kind, "label": obj.label, "state": dict(obj.state)}
            for obj in self.objs.values()
        ]

    # ---- serialization --------------------------------------------------

    def to_json(self) -> dict:
        return {
            "schema": 1,
            "objects": [
                {
                    "id": obj.id,
                    "kind": obj.kind,
                    "op": obj.op,
                    "label": obj.label,
                    "params": copy.deepcopy(obj.params),
                }
                for obj in self.objs.values()
            ],
            "relations": [],
            "metadata": {
                "counters": dict(self._counters),
                "macros": copy.deepcopy(self.macros),
            },
        }

    @classmethod
    def from_json(cls, data: dict) -> Figure:
        if not isinstance(data, dict):
            raise TypeError("figure JSON must be an object")
        figure = cls()
        metadata = data.get("metadata", {})
        if not isinstance(metadata, dict):
            raise TypeError("figure metadata must be an object")
        stored = metadata.get("counters", {})
        if not isinstance(stored, dict):
            raise TypeError("figure counters must be an object")
        counters = {
            str(key): int(value)
            for key, value in stored.items()
            if isinstance(value, int) and not isinstance(value, bool)
        }
        macros = metadata.get("macros", {})
        if not isinstance(macros, dict):
            raise TypeError("figure macros must be an object")
        figure.macros = copy.deepcopy(macros)
        entries = data.get("objects", [])
        if not isinstance(entries, list):
            raise TypeError("figure objects must be a list")
        for entry in entries:
            if not isinstance(entry, dict):
                raise TypeError("each figure object must be an object")
            if "id" not in entry or "kind" not in entry:
                raise ValueError("each figure object needs an id and a kind")
            obj = Obj(
                id=entry["id"],
                kind=entry["kind"],
                op=entry.get("op", ""),
                label=entry.get("label"),
                params=copy.deepcopy(entry.get("params", {})),
            )
            if obj.id in figure.objs:
                raise DuplicateObjectError(obj.id)
            figure.objs[obj.id] = obj
            match = re.match(r"^([A-Za-z]+)(\d+)$", str(obj.id))
            if match:
                prefix, number = match.group(1), int(match.group(2))
                counters[prefix] = max(counters.get(prefix, 0), number + 1)
        figure._counters = counters
        figure.compute()
        return figure

    def clone(self) -> Figure:
        return Figure.from_json(self.to_json())

    # ---- undo/redo ------------------------------------------------------

    def _snapshot(self) -> None:
        self._undo.append(self.to_json())
        if len(self._undo) > 100:
            self._undo.pop(0)
        self._redo.clear()

    def undo(self) -> bool:
        """Undo the last change; return False when there is nothing to undo."""
        if not self._undo:
            return False
        self._redo.append(self.to_json())
        self._restore(self._undo.pop())
        return True

    def redo(self) -> bool:
        """Redo the last undone change; return False when there is nothing to redo."""
        if not self._redo:
            return False
        self._undo.append(self.to_json())
        self._restore(self._redo.pop())
        return True

    def _restore(self, data: dict) -> None:
        self._counters = dict(data.get("metadata", {}).get("counters", {}))
        self.macros = copy.deepcopy(data.get("metadata", {}).get("macros", {}))
        self.objs = {}
        for entry in data.get("objects", []):
            obj = Obj(
                id=entry["id"],
                kind=entry["kind"],
                op=entry.get("op", ""),
                label=entry.get("label"),
                params=copy.deepcopy(entry.get("params", {})),
            )
            self.objs[obj.id] = obj
        self.compute()
