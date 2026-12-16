"""Evaluation of relation expressions against a figure.

Every evaluation returns a value *and* a margin. The margin is the signed
distance from the truth: zero means exactly satisfied, negative means how far
off it is. That is what lets ``check_relation`` report evidence rather than a
bare yes or no.
"""

from __future__ import annotations

import math

from .. import geom
from ..core import Figure
from ..errors import GeometerError
from .parse import Node, parse


class RelationError(GeometerError):
    """Raised when a relation cannot be evaluated against the figure."""


class Result:
    """The outcome of evaluating an expression."""

    __slots__ = ("margin", "value")

    def __init__(self, value, margin: float = 0.0):
        self.value = value
        self.margin = margin

    def __repr__(self) -> str:
        return f"Result(value={self.value!r}, margin={self.margin!r})"


# ---- geometry helpers on figure states ----------------------------------


def _require_number(value, context: str):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RelationError(f"{context} expects a number")
    return value


def _require_finite(value, context: str):
    if isinstance(value, float) and not math.isfinite(value):
        raise RelationError(f"{context} produced a non-finite value")
    if isinstance(value, complex):
        raise RelationError(f"{context} produced a complex number")
    return value


def _point(obj):
    st = getattr(obj, "state", None)
    if not isinstance(st, dict) or "x" not in st or "y" not in st:
        name = getattr(obj, "id", type(obj).__name__)
        raise RelationError(f"{name} is not a point")
    return (st["x"], st["y"])


def _line(obj):
    st = getattr(obj, "state", None)
    if not isinstance(st, dict) or "a" not in st or "b" not in st:
        name = getattr(obj, "id", type(obj).__name__)
        raise RelationError(f"{name} is not a line")
    return st["a"], st["b"]


def _direction(obj):
    a, b = _line(obj)
    return geom.sub(b, a)


def _unit_direction(obj):
    return geom.unit(_direction(obj))


# ---- measurements -------------------------------------------------------


def _m_dist(args):
    a, b = args
    return geom.dist(_point(a), _point(b))


def _m_ang(args):
    a, b, c = args
    return geom.triangle_angles(_point(a), _point(b), _point(c))[1]


def _m_ratio(args):
    a, b, c, d = args
    pa, pb, pc, pd = (_point(o) for o in (a, b, c, d))
    denom = geom.dist(pc, pd)
    if denom <= geom.EPS:
        raise RelationError("ratio has a zero denominator")
    return geom.dist(pa, pb) / denom


def _m_area(args):
    (poly,) = args
    st = poly.state
    if "pts" not in st:
        raise RelationError(f"{poly.id} is not a polygon")
    pts = st["pts"]
    if len(pts) < 3:
        raise RelationError("a polygon needs at least three points")
    total = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        total += p[0] * q[1] - q[0] * p[1]
    return abs(total) / 2.0


def _m_x(args):
    (p,) = args
    return _point(p)[0]


def _m_y(args):
    (p,) = args
    return _point(p)[1]


MEASUREMENTS = {
    "dist": _m_dist,
    "ang": _m_ang,
    "ratio": _m_ratio,
    "area": _m_area,
    "x": _m_x,
    "y": _m_y,
}


# ---- predicates ---------------------------------------------------------


def _p_collinear(args):
    a, b, c = args
    pa, pb, pc = (_point(o) for o in (a, b, c))
    base = geom.dist(pa, pb)
    if base <= geom.EPS:
        raise RelationError("collinear is undefined for coincident points")
    deviation = abs(geom.cross(geom.sub(pb, pa), geom.sub(pc, pa))) / base
    return deviation <= 1e-9, -deviation


def _p_concyclic(args):
    a, b, c, d = args
    pa, pb, pc, pd = (_point(o) for o in (a, b, c, d))
    # Translate to the first point before building the 4x4 determinant: the
    # absolute x^2+y^2 terms otherwise cause catastrophic cancellation far
    # from the origin.
    ox, oy = pa
    det = []
    for px, py in (pa, pb, pc, pd):
        qx, qy = px - ox, py - oy
        det.extend((qx * qx + qy * qy, qx, qy, 1))
    value = _det4(tuple(det))
    scale = max(
        1.0, max(geom.dist(p, q) for p in (pa, pb, pc) for q in (pa, pb, pc, pd))
    )
    deviation = abs(value) / (scale**4)
    return deviation <= 1e-9, -deviation


def _det4(m):
    """The determinant of the 4x4 concyclicity matrix."""
    rows = [m[0:4], m[4:8], m[8:12], m[12:16]]
    total = 0.0
    for col in range(4):
        minor = [row[:col] + row[col + 1 :] for row in rows[1:]]
        sign = 1 if col % 2 == 0 else -1
        total += sign * rows[0][col] * _det3(minor)
    return total


def _det3(m):
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def _p_parallel(args):
    l1, l2 = args
    d1, d2 = _unit_direction(l1), _unit_direction(l2)
    sine = abs(geom.cross(d1, d2))
    return sine <= 1e-9, -sine


def _p_perp(args):
    l1, l2 = args
    d1, d2 = _unit_direction(l1), _unit_direction(l2)
    cosine = abs(geom.dot(d1, d2))
    return cosine <= 1e-9, -cosine


def _p_equal_dist(args):
    a, b, c, d = args
    first = geom.dist(_point(a), _point(b))
    second = geom.dist(_point(c), _point(d))
    deviation = abs(first - second)
    return deviation <= 1e-9, -deviation


def _p_midpoint(args):
    m, a, b = args
    pm, pa, pb = (_point(o) for o in (m, a, b))
    deviation = geom.dist(pm, geom.lerp(pa, pb, 0.5))
    return deviation <= 1e-9, -deviation


def _p_on(args):
    p, obj = args
    pp = _point(p)
    st = getattr(obj, "state", None)
    if not isinstance(st, dict):
        raise RelationError("on expects a geometric object as its second argument")
    if "center" in st and "r" in st and "start" in st and "end" in st:
        deviation = geom.point_on_arc(pp, st)
        return deviation <= 1e-9, -deviation
    if "center" in st and "r" in st:
        deviation = abs(geom.dist(pp, st["center"]) - st["r"])
        return deviation <= 1e-9, -deviation
    if "a" in st and "b" in st:
        deviation = geom.dist(pp, geom.project_point(pp, st["a"], st["b"]))
        return deviation <= 1e-9, -deviation
    raise RelationError(f"cannot test whether a point lies on {getattr(obj, 'id', 'object')}")


def _side_ratios(a, b, c):
    la, lb, lc = geom.sides(_point(a), _point(b), _point(c))
    return (la, lb, lc)


def _p_similar(args):
    a1, b1, c1, a2, b2, c2 = args
    s1 = sorted(_side_ratios(a1, b1, c1))
    s2 = sorted(_side_ratios(a2, b2, c2))
    base1, base2 = s1[0], s2[0]
    if base1 <= geom.EPS or base2 <= geom.EPS:
        raise RelationError("degenerate triangle")
    # Sorting the side lengths makes the comparison independent of how the
    # vertices are labelled (mirrored triangles are similar too).
    r1 = tuple(x / base1 for x in s1)
    r2 = tuple(x / base2 for x in s2)
    best = max(abs(r1[i] - r2[i]) for i in range(3))
    return best <= 1e-9, -best


def _p_congruent(args):
    a1, b1, c1, a2, b2, c2 = args
    s1 = sorted(_side_ratios(a1, b1, c1))
    s2 = sorted(_side_ratios(a2, b2, c2))
    scale = max(max(s1), max(s2), 1.0)
    deviation = max(abs(x - y) for x, y in zip(s1, s2)) / scale
    return deviation <= 1e-9, -deviation


PREDICATE_FNS = {
    "collinear": _p_collinear,
    "concyclic": _p_concyclic,
    "parallel": _p_parallel,
    "perp": _p_perp,
    "equal_dist": _p_equal_dist,
    "midpoint": _p_midpoint,
    "on": _p_on,
    "similar": _p_similar,
    "congruent": _p_congruent,
}


# ---- evaluation ---------------------------------------------------------


def evaluate_detailed(node: Node, figure: Figure, tolerance: float = 1e-9) -> Result:
    """Evaluate an expression, returning its value and its signed margin.

    Comparison and predicate expressions honor ``tolerance``: comparisons use
    a relative tolerance scaled by the larger operand magnitude, while
    predicates compare their deviation-like margin against ``tolerance``.
    """
    kind = node.kind

    if kind == "num":
        return Result(node.value)

    if kind == "ref":
        obj = figure.resolve(node.name)
        return Result(obj)

    if kind == "call":
        args = [evaluate_detailed(a, figure, tolerance) for a in node.args]
        if node.name in MEASUREMENTS:
            value = MEASUREMENTS[node.name]([a.value for a in args])
            return Result(_require_finite(value, node.name))
        if node.name in PREDICATE_FNS:
            _value, margin = PREDICATE_FNS[node.name]([a.value for a in args])
            deviation = -float(margin)
            return Result(deviation <= tolerance, margin)
        raise RelationError(f"unknown function {node.name!r}")

    if kind == "unary":
        inner = evaluate_detailed(node.args[0], figure, tolerance)
        _require_number(inner.value, "unary minus")
        return Result(-inner.value, -inner.margin)

    if kind == "binop":
        left = evaluate_detailed(node.args[0], figure, tolerance)
        right = evaluate_detailed(node.args[1], figure, tolerance)
        op = node.op
        _require_number(left.value, f"operator {op!r}")
        _require_number(right.value, f"operator {op!r}")
        if op == "+":
            value = left.value + right.value
        elif op == "-":
            value = left.value - right.value
        elif op == "*":
            value = left.value * right.value
        elif op == "/":
            if right.value == 0:
                raise ZeroDivisionError("division by zero")
            value = left.value / right.value
        elif op == "^":
            try:
                value = left.value**right.value
            except (OverflowError, ValueError) as exc:
                raise RelationError(f"cannot raise to that power: {exc}") from exc
        else:
            raise RelationError(f"unknown operator {op!r}")
        _require_finite(value, f"operator {op!r}")
        return Result(value, min(left.margin, right.margin))

    if kind == "compare":
        left = evaluate_detailed(node.args[0], figure, tolerance)
        right = evaluate_detailed(node.args[1], figure, tolerance)
        if not isinstance(left.value, (int, float)) or not isinstance(
            right.value, (int, float)
        ):
            raise RelationError("can only compare numbers")
        residual = left.value - right.value
        scale = max(abs(left.value), abs(right.value))
        threshold = tolerance * scale
        op = node.op
        if op == "==":
            holds = abs(residual) <= threshold
        elif op == "!=":
            holds = abs(residual) > threshold
        elif op == "<=":
            holds = residual <= threshold
        elif op == ">=":
            holds = residual >= -threshold
        elif op == "<":
            holds = residual < -threshold
        elif op == ">":
            holds = residual > threshold
        else:
            raise RelationError(f"unknown comparison {op!r}")
        return Result(holds, -abs(residual))

    if kind == "boolop":
        left = evaluate_detailed(node.args[0], figure, tolerance)
        right = evaluate_detailed(node.args[1], figure, tolerance)
        if not isinstance(left.value, bool) or not isinstance(right.value, bool):
            raise RelationError(f"operator {node.op!r} needs relations, not numbers")
        if node.op == "and":
            return Result(left.value and right.value, min(left.margin, right.margin))
        if node.op == "or":
            return Result(left.value or right.value, max(left.margin, right.margin))
        raise RelationError(f"unknown boolean operator {node.op!r}")

    if kind == "not":
        inner = evaluate_detailed(node.args[0], figure, tolerance)
        if not isinstance(inner.value, bool):
            raise RelationError("'not' needs a relation, not a number")
        return Result(not inner.value, -inner.margin)

    raise RelationError(f"cannot evaluate node of kind {kind!r}")


def evaluate(node: Node, figure: Figure):
    """Evaluate an expression and return just the value."""
    return evaluate_detailed(node, figure).value


def check_relation(figure: Figure, expr: str, tolerance: float = 1e-9) -> dict:
    """Evaluate a relation and report what was found.

    The report always carries the residual and the margin, so a caller can
    see how close the relation came to holding rather than only whether it did.
    """
    node = parse(expr)
    try:
        tolerance = float(tolerance)
    except (TypeError, ValueError) as exc:
        raise RelationError("tolerance must be a finite non-negative number") from exc
    if not math.isfinite(tolerance) or tolerance < 0:
        raise RelationError("tolerance must be a finite non-negative number")
    result = evaluate_detailed(node, figure, tolerance)

    if isinstance(result.value, bool):
        residual = -result.margin
        holds = result.value
        margin = result.margin
    else:
        if not isinstance(result.value, (int, float)):
            raise RelationError(
                "expression must evaluate to a number or a relation, not an object"
            )
        residual = float(result.value)
        if not math.isfinite(residual):
            raise RelationError("expression produced a non-finite value")
        holds = abs(residual) <= tolerance
        margin = -abs(residual)

    return {
        "expression": expr,
        "holds": bool(holds),
        "residual": residual,
        "margin": margin,
        "tolerance": tolerance,
    }
