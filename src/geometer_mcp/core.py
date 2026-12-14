from __future__ import annotations

import copy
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
        self._counters[prefix] = n + 1
        return f"{prefix}{n}"

    def resolve(self, ref: str | Obj) -> Obj:
        if isinstance(ref, Obj):
            return ref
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
        normalized = {**spec.defaults, **args}
        for pname, ptype in spec.params:
            if ptype == "ref" and pname in normalized:
                normalized[pname] = self.resolve(normalized[pname]).id
            elif ptype == "pointlist" and pname in normalized:
                normalized[pname] = [self.resolve(v).id for v in normalized[pname]]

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
                value = obj.params.get(pname, spec.defaults.get(pname))
                if ptype == "ref":
                    resolved[pname] = self.resolve(value)
                elif ptype == "pointlist":
                    resolved[pname] = [self.resolve(v) for v in value]
                else:
                    resolved[pname] = value
            obj.state = spec.fn(self, resolved)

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
        figure = cls()
        figure._counters = dict(data.get("metadata", {}).get("counters", {}))
        figure.macros = copy.deepcopy(data.get("metadata", {}).get("macros", {}))
        for entry in data.get("objects", []):
            obj = Obj(
                id=entry["id"],
                kind=entry["kind"],
                op=entry.get("op", ""),
                label=entry.get("label"),
                params=copy.deepcopy(entry.get("params", {})),
            )
            figure.objs[obj.id] = obj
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
