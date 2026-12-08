"""User-defined macros: named sequences of constructions replayed on new
inputs, like The Geometer's Sketchpad's custom tools.

Step arguments use two kinds of placeholder:

- ``"$A"`` binds to the object supplied for input ``A``;
- ``"@0"`` refers to the object created by step 0 of the same macro.
"""

from __future__ import annotations

import copy

from ..errors import DegenerateError, UnknownObjectError, UnknownOpError
from ..registry import REGISTRY, op


def _placeholders(value, found: set[str]) -> None:
    if isinstance(value, str):
        if value.startswith("$") and len(value) > 1:
            found.add(value[1:])
    elif isinstance(value, list):
        for item in value:
            _placeholders(item, found)
    elif isinstance(value, dict):
        for item in value.values():
            _placeholders(item, found)


def _substitute(value, bindings: dict, results: list[str]):
    if isinstance(value, str):
        if value.startswith("$"):
            name = value[1:]
            if name not in bindings:
                raise DegenerateError(f"missing binding for macro input {name!r}")
            return bindings[name]
        if value.startswith("@"):
            try:
                return results[int(value[1:])]
            except (ValueError, IndexError) as exc:
                raise DegenerateError(f"bad macro step reference {value!r}") from exc
        return value
    if isinstance(value, list):
        return [_substitute(item, bindings, results) for item in value]
    if isinstance(value, dict):
        return {key: _substitute(item, bindings, results) for key, item in value.items()}
    return value


@op(
    "mc_define",
    family="mc",
    params=[("name", "string"), ("steps", "array")],
    returns="macro",
    doc="Define a macro from a list of steps. Each step is "
    '{"op": <operation>, "args": {...}}; use "$input" for a bound input and '
    '"@i" for the object created by an earlier step.',
    action=True,
)
def mc_define(f, args):
    name = str(args["name"])
    steps = copy.deepcopy(args["steps"])
    if not isinstance(steps, list) or not steps:
        raise DegenerateError("a macro needs at least one step")
    for step in steps:
        if not isinstance(step, dict) or "op" not in step or "args" not in step:
            raise DegenerateError("each macro step needs 'op' and 'args'")
        if step["op"] not in REGISTRY:
            raise UnknownOpError(step["op"])
    inputs: set[str] = set()
    for step in steps:
        _placeholders(step["args"], inputs)
    f._snapshot()
    f.macros[name] = {"steps": steps, "inputs": sorted(inputs)}
    return {"name": name, "inputs": sorted(inputs), "steps": len(steps)}


@op(
    "mc_apply",
    family="mc",
    params=[("name", "string"), ("bindings", "object")],
    returns="macro_result",
    doc="Apply a defined macro with the given input bindings; returns the ids "
    "of the objects it created.",
    action=True,
)
def mc_apply(f, args):
    name = str(args["name"])
    macro = f.macros.get(name)
    if macro is None:
        raise UnknownObjectError(name)
    bindings = dict(args.get("bindings") or {})
    missing = [item for item in macro["inputs"] if item not in bindings]
    if missing:
        raise DegenerateError(f"missing bindings: {', '.join(missing)}")

    before = f.to_json()
    undo = list(f._undo)
    redo = list(f._redo)
    created: list[str] = []
    try:
        for step in macro["steps"]:
            step_args = _substitute(step["args"], bindings, created)
            created.append(f.call(step["op"], step_args).id)
    except Exception:
        f._restore(before)
        f._undo = undo
        f._redo = redo
        raise
    return created


@op(
    "mc_list",
    family="mc",
    params=[],
    returns="macro_list",
    doc="List the macros defined on this figure.",
    action=True,
)
def mc_list(f, args):
    return [
        {"name": name, "inputs": list(macro["inputs"]), "steps": len(macro["steps"])}
        for name, macro in sorted(f.macros.items())
    ]


@op(
    "mc_delete",
    family="mc",
    params=[("name", "string")],
    returns="macro_delete",
    doc="Delete a macro by name.",
    action=True,
)
def mc_delete(f, args):
    name = str(args["name"])
    if name not in f.macros:
        raise UnknownObjectError(name)
    f._snapshot()
    del f.macros[name]
    return {"deleted": name}
