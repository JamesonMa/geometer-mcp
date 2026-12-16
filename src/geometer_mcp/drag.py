"""Drag-testing a relation across a joint sample of every parameter.

The report is evidence, never a proof. It says how many configurations the
construction could complete, how many satisfied the relation, and which valid
configuration came closest to breaking it.
"""

from __future__ import annotations

import copy
import math
import random
from dataclasses import dataclass

from . import geom
from .core import Figure
from .errors import GeometerError
from .rel.evaluate import RelationError, evaluate_detailed
from .rel.parse import parse

# Operations whose stored scalars are free parameters the drag may vary.
PARAMETER_AXES: dict[str, tuple[str, ...]] = {
    "pt_free": ("x", "y"),
    "pt_on_line": ("t",),
    "pt_on_segment": ("t",),
    "pt_on_ray": ("t",),
    "pt_on_arc": ("t",),
    "pt_on_circle": ("angle",),
}


@dataclass
class DragReport:
    """The outcome of a drag-test, with its honesty contract intact."""

    expression: str
    total: int
    valid: int
    invalid: int
    holds: int
    fails: int
    max_residual: float
    min_margin: float
    worst: dict | None
    seed: int
    valid_fraction: float
    inconclusive: bool
    png: bytes | None
    tolerance: float


def _figure_scale(figure: Figure) -> float:
    """The bounding-box diagonal of the current figure, never zero."""
    points: list[tuple[float, float]] = []
    for obj in figure.objs.values():
        st = obj.state
        if not st:
            continue
        if "x" in st and "y" in st:
            points.append((float(st["x"]), float(st["y"])))
        if "a" in st and "b" in st:
            points.append(tuple(st["a"]))
            points.append(tuple(st["b"]))
        if "center" in st and "r" in st:
            cx, cy = st["center"]
            r = float(st["r"])
            points.extend([(cx - r, cy - r), (cx + r, cy + r)])
        if "pts" in st:
            points.extend(tuple(p) for p in st["pts"])
        if "lines" in st:
            for line in st["lines"]:
                points.append(tuple(line["a"]))
                points.append(tuple(line["b"]))
        if "samples" in st:
            points.extend(tuple(p) for p in st["samples"])
    if not points:
        return 1.0
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    diagonal = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
    return diagonal if diagonal > geom.EPS else 1.0


def _range_from(source, axis: str, single: bool):
    """Pull one axis range out of an override or a declared ``range`` value."""
    if source is None:
        return None
    if isinstance(source, dict):
        value = source.get(axis)
    elif single:
        value = source
    else:
        value = None
    if value is None:
        return None
    lo, hi = value
    return float(lo), float(hi)


def _parameters(figure: Figure, default_half_width: float, overrides: dict) -> list[dict]:
    """Every draggable scalar, with the interval it is drawn from."""
    parameters = []
    for obj in figure.objs.values():
        axes = PARAMETER_AXES.get(obj.op)
        if axes is None:
            continue
        single = len(axes) == 1
        override = overrides.get(obj.id)
        if override is None and obj.label is not None:
            override = overrides.get(obj.label)
        declared = obj.params.get("range")
        for axis in axes:
            current = float(obj.params[axis])
            interval = _range_from(override, axis, single)
            if interval is None:
                interval = _range_from(declared, axis, single)
            if interval is None:
                interval = (current - default_half_width, current + default_half_width)
            parameters.append(
                {
                    "obj": obj,
                    "axis": axis,
                    "current": current,
                    "range": interval,
                }
            )
    return parameters


def _patched(figure_json: dict, values: dict[tuple[str, str], float]) -> Figure:
    data = copy.deepcopy(figure_json)
    by_id = {entry["id"]: entry for entry in data["objects"]}
    for (obj_id, axis), value in values.items():
        by_id[obj_id]["params"][axis] = value
    return Figure.from_json(data)


def _classify(result, tolerance: float, scale: float):
    """Turn an evaluation into (holds, residual, margin).

    Comparison and predicate expressions were already decided in
    ``evaluate_detailed`` with ``tolerance``. A bare numeric residual is
    compared relative to ``scale`` (the figure's bounding-box diagonal).
    """
    if isinstance(result.value, bool):
        return result.value, -result.margin, result.margin
    if not isinstance(result.value, (int, float)) or isinstance(
        result.value, float
    ) and not math.isfinite(result.value):
        raise GeometerError("the expression does not produce a number or relation")
    residual = float(result.value)
    threshold = tolerance * max(float(scale), 1e-300)
    return abs(residual) <= threshold, residual, -abs(residual)


def _render(values: dict[tuple[str, str], float], figure_json: dict, fallback: Figure):
    from .render import render_snapshot

    try:
        target = _patched(figure_json, values)
    except GeometerError:
        target = fallback
    return render_snapshot(target, labels=True, size=(640, 480))[0]


def drag_test(
    figure: Figure,
    expr: str,
    n: int = 200,
    seed: int = 0,
    tol: float = 1e-6,
    ranges: dict | None = None,
    exact: bool = False,
) -> DragReport:
    """Sample every parameter jointly and report how the relation fares.

    ``exact`` is accepted for interface symmetry; the spec keeps exact checks
    off the per-sample path, so it has no effect here.
    """
    # A malformed expression is a caller error, not a failed sample. Evaluating
    # once up front also resolves every reference, so an unknown label raises
    # here instead of silently poisoning the sample denominator.
    tol = float(tol)
    if not math.isfinite(tol) or tol < 0:
        raise ValueError("tol must be a finite non-negative number")
    node = parse(expr)
    initial = evaluate_detailed(node, figure, tolerance=tol)
    if not isinstance(initial.value, (bool, int, float)):
        raise RelationError(
            "the expression does not produce a number or relation"
        )
    if isinstance(initial.value, float) and not math.isfinite(initial.value):
        raise RelationError("the expression produced a non-finite value")
    overrides = dict(ranges or {})
    figure_json = figure.to_json()
    scale = _figure_scale(figure)
    parameters = _parameters(figure, 0.2 * scale, overrides)

    centre = {(p["obj"].id, p["axis"]): p["current"] for p in parameters}
    samples: list[dict[tuple[str, str], float]] = [centre]
    for parameter in parameters:
        lo, hi = parameter["range"]
        key = (parameter["obj"].id, parameter["axis"])
        samples.append({**centre, key: lo})
        samples.append({**centre, key: hi})

    rng = random.Random(seed)
    for _ in range(max(0, int(n))):
        samples.append(
            {
                (p["obj"].id, p["axis"]): rng.uniform(*p["range"])
                for p in parameters
            }
        )

    valid = 0
    invalid = 0
    holds = 0
    fails = 0
    max_residual = 0.0
    min_margin = 0.0
    worst = None
    worst_values: dict[tuple[str, str], float] | None = None

    for sample in samples:
        try:
            candidate = _patched(figure_json, sample)
            result = evaluate_detailed(node, candidate, tolerance=tol)
            satisfied, residual, margin = _classify(result, tol, scale)
        except (GeometerError, ArithmeticError, ValueError, TypeError):
            invalid += 1
            continue

        valid += 1
        if satisfied:
            holds += 1
        else:
            fails += 1
        max_residual = max(max_residual, abs(residual))
        min_margin = min(min_margin, margin)
        if worst is None or abs(residual) > abs(worst["residual"]):
            worst = {
                "params": {f"{oid}.{axis}": value for (oid, axis), value in sample.items()},
                "residual": residual,
                "margin": margin,
                "holds": bool(satisfied),
            }
            worst_values = sample

    total = len(samples)
    valid_fraction = valid / total if total else 0.0
    png = _render(worst_values, figure_json, figure) if worst_values is not None else _render(
        centre, figure_json, figure
    )

    return DragReport(
        expression=expr,
        total=total,
        valid=valid,
        invalid=invalid,
        holds=holds,
        fails=fails,
        max_residual=max_residual,
        min_margin=min_margin,
        worst=worst,
        seed=seed,
        valid_fraction=valid_fraction,
        inconclusive=valid_fraction < 0.5,
        png=png,
        tolerance=tol,
    )
