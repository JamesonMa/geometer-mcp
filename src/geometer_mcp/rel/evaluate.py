"""Evaluation of relation expressions against a figure.

Every evaluation returns a value *and* a margin. The margin is the signed
distance from the truth: zero means exactly satisfied, negative means how far
off it is. That is what lets ``check_relation`` report evidence rather than a
bare yes or no.
"""

from __future__ import annotations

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


def _point(obj):
    st = obj.state
    if "x" not in st or "y" not in st:
        raise RelationError(f"{obj.id} is not a point")
    return (st["x"], st["y"])


def _line(obj):
    st = obj.state
    if "a" not in st or "b" not in st:
        raise RelationError(f"{obj.id} is not a line")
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
    deviation = abs(geom.cross(geom.sub(pb, pa), geom.sub(pc, pa))) / geom.dist(pa, pb)
    return deviation <= 1e-9, -deviation


def _p_concyclic(args):
    a, b, c, d = args
    pa, pb, pc, pd = (_point(o) for o in (a, b, c, d))
    # the determinant test for concyclicity
    ax, ay = pa
    bx, by = pb
    cx, cy = pc
    dx, dy = pd
    det = (
        ax * ax + ay * ay,
        ax,
        ay,
        1,
        bx * bx + by * by,
        bx,
        by,
        1,
        cx * cx + cy * cy,
        cx,
        cy,
        1,
        dx * dx + dy * dy,
        dx,
        dy,
        1,
    )
    value = _det4(det)
    scale = max(1.0, max(geom.dist(p, q) for p in (pa, pb, pc) for q in (pa, pb, pc, pd)))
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
    st = obj.state
    if "center" in st and "r" in st:
        deviation = abs(geom.dist(pp, st["center"]) - st["r"])
        return deviation <= 1e-9, -deviation
    if "a" in st and "b" in st:
        deviation = geom.dist(pp, geom.project_point(pp, st["a"], st["b"]))
        return deviation <= 1e-9, -deviation
    raise RelationError(f"cannot test whether a point lies on {obj.id}")


def _side_ratios(a, b, c):
    la, lb, lc = geom.sides(_point(a), _point(b), _point(c))
    return (la, lb, lc)


def _p_similar(args):
    a1, b1, c1, a2, b2, c2 = args
    s1 = _side_ratios(a1, b1, c1)
    s2 = _side_ratios(a2, b2, c2)
    base1, base2 = min(s1), min(s2)
    if base1 <= geom.EPS or base2 <= geom.EPS:
        raise RelationError("degenerate triangle")
    # normalise each triangle by its own shortest side, so the comparison does
    # not depend on the size of either triangle
    r1 = tuple(x / base1 for x in s1)
    r2 = tuple(x / base2 for x in s2)
    # the side order may be rotated, so try all three correspondences
    best = min(
        max(abs(r1[i] - r2[(i + shift) % 3]) for i in range(3)) for shift in range(3)
    )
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


def evaluate_detailed(node: Node, figure: Figure) -> Result:
    """Evaluate an expression, returning its value and its signed margin."""
    kind = node.kind

    if kind == "num":
        return Result(node.value)

    if kind == "ref":
        obj = figure.resolve(node.name)
        return Result(obj)

    if kind == "call":
        args = [evaluate_detailed(a, figure) for a in node.args]
        if node.name in MEASUREMENTS:
            return Result(MEASUREMENTS[node.name]([a.value for a in args]))
        if node.name in PREDICATE_FNS:
            value, margin = PREDICATE_FNS[node.name]([a.value for a in args])
            return Result(value, margin)
        raise RelationError(f"unknown function {node.name!r}")

    if kind == "unary":
        inner = evaluate_detailed(node.args[0], figure)
        return Result(-inner.value, -inner.margin)

    if kind == "binop":
        left = evaluate_detailed(node.args[0], figure)
        right = evaluate_detailed(node.args[1], figure)
        op = node.op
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
        return Result(value, min(left.margin, right.margin))

    if kind == "compare":
        left = evaluate_detailed(node.args[0], figure)
        right = evaluate_detailed(node.args[1], figure)
        if not isinstance(left.value, (int, float)) or not isinstance(
            right.value, (int, float)
        ):
            raise RelationError("can only compare numbers")
        residual = left.value - right.value
        op = node.op
        if op == "==":
            holds = abs(residual) <= 1e-9
        elif op == "!=":
            holds = abs(residual) > 1e-9
        elif op == "<=":
            holds = residual <= 1e-9
        elif op == ">=":
            holds = residual >= -1e-9
        elif op == "<":
            holds = residual < -1e-9
        elif op == ">":
            holds = residual > 1e-9
        else:
            raise RelationError(f"unknown comparison {op!r}")
        return Result(holds, -abs(residual))

    if kind == "boolop":
        left = evaluate_detailed(node.args[0], figure)
        right = evaluate_detailed(node.args[1], figure)
        if node.op == "and":
            return Result(bool(left.value) and bool(right.value), min(left.margin, right.margin))
        if node.op == "or":
            return Result(bool(left.value) or bool(right.value), max(left.margin, right.margin))
        raise RelationError(f"unknown boolean operator {node.op!r}")

    if kind == "not":
        inner = evaluate_detailed(node.args[0], figure)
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
    result = evaluate_detailed(node, figure)

    if isinstance(result.value, bool):
        residual = -result.margin
        holds = result.value
        margin = result.margin
    else:
        residual = float(result.value)
        holds = abs(residual) <= tolerance
        margin = -abs(residual)

    return {
        "expression": expr,
        "holds": bool(holds),
        "residual": residual,
        "margin": margin,
        "tolerance": tolerance,
    }
