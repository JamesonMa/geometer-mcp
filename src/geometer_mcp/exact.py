"""Exact checking at the current configuration.

Numbers are promoted to sympy rationals or simple quadratic surds; the relation
is then evaluated and simplified. This is not a symbolic proof over free
parameters: if the coordinates cannot be represented exactly, or sympy cannot
decide, the answer is ``unavailable`` rather than a guess.
"""

from __future__ import annotations

import math
from itertools import permutations

import sympy as sp

from .errors import GeometerError
from .rel.parse import parse


class _Unavailable(Exception):
    """The configuration cannot be represented or decided exactly."""


_PREDICATE_NAMES = {
    "collinear",
    "concyclic",
    "parallel",
    "perp",
    "equal_dist",
    "midpoint",
    "on",
    "similar",
    "congruent",
}


# ---- number recognition -------------------------------------------------


def _squarefree(value: int) -> tuple[int, int]:
    """Return (square part, squarefree part) with value = square * squarefree."""
    square, rest = 1, value
    factor = 2
    while factor * factor <= rest:
        while rest % (factor * factor) == 0:
            square *= factor
            rest //= factor * factor
        factor += 1 if factor == 2 else 2
    return square, rest


def _surd(value: sp.Rational) -> sp.Expr:
    num_square, num_free = _squarefree(int(value.p))
    den_square, den_free = _squarefree(int(value.q))
    square = sp.Rational(num_square, den_square)
    if num_free == den_free:
        return square
    return square * sp.sqrt(sp.Rational(num_free, den_free))


def _close(a: float, b: float, tolerance: float = 1e-13) -> bool:
    return abs(a - b) <= tolerance * max(1.0, abs(a), abs(b))


def _exact_number(value) -> sp.Expr:
    if isinstance(value, bool):
        raise _Unavailable("a boolean is not a number")
    v = float(value)
    if not math.isfinite(v):
        raise _Unavailable(f"{v!r} is not finite")
    if abs(v - round(v)) <= 1e-13 * max(1.0, abs(v)):
        return sp.Integer(round(v))
    # Keep the denominator small: a huge denominator is how an irrational
    # number masquerades as a rational. Construction coordinates in v1 have
    # small denominators; anything else goes down the surd path.
    rational = sp.Rational(v).limit_denominator(10**4)
    if _close(float(rational), v):
        return rational
    square = sp.Rational(v * v).limit_denominator(10**5)
    if _close(float(square), v * v, 1e-13):
        root = _surd(square)
        return root if v >= 0 else -root
    raise _Unavailable(f"{v!r} is not a small rational or quadratic surd")


def _convert(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return _exact_number(value)
    if isinstance(value, tuple):
        return tuple(_convert(item) for item in value)
    if isinstance(value, list):
        return [_convert(item) for item in value]
    return value


class _ExactObject:
    __slots__ = ("kind", "state")

    def __init__(self, kind: str, state: dict):
        self.kind = kind
        self.state = {key: _convert(value) for key, value in state.items()}


# ---- evaluation helpers ------------------------------------------------


def _xy(obj):
    if not isinstance(obj, _ExactObject) or "x" not in obj.state:
        raise _Unavailable(f"{getattr(obj, 'kind', obj)!r} is not a point")
    return obj.state["x"], obj.state["y"]


def _endpoints(obj):
    if not isinstance(obj, _ExactObject) or "a" not in obj.state:
        raise _Unavailable("expected a line-like object")
    return obj.state["a"], obj.state["b"]


def _d2(p, q):
    return (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2


def _dist(p, q):
    return sp.sqrt(_d2(p, q))


def _tri(value):
    if value is True:
        return True
    if value is False:
        return False
    return None


def _decide_sign(expr) -> int | None:
    """Return -1, 0 or +1 when sympy can decide the sign, else None."""
    simplified = sp.simplify(sp.expand(expr))
    if simplified.is_finite is False:
        return None
    if simplified == 0 or simplified.is_zero is True:
        return 0
    if simplified.is_positive is True:
        return 1
    if simplified.is_negative is True:
        return -1
    return None


def _exact_arc_residual(p, state):
    """0 when the on-circle point lies on the arc, 1 when outside, else None."""
    center = state["center"]
    r = state["r"]
    start = state["start"]
    end = state["end"]
    ccw = bool(state.get("ccw", True))
    start_f = float(sp.N(start))
    end_f = float(sp.N(end))
    sweep_f = (end_f - start_f) % 360.0 if ccw else (start_f - end_f) % 360.0
    if sweep_f <= 1e-12:
        return sp.Integer(0)
    px, py = p[0] - center[0], p[1] - center[1]
    sx = r * sp.cos(sp.rad(start))
    sy = r * sp.sin(sp.rad(start))
    ex = r * sp.cos(sp.rad(end))
    ey = r * sp.sin(sp.rad(end))

    def same(vx, vy):
        return (
            _decide_zero(px - vx) is True and _decide_zero(py - vy) is True
        )

    if same(sx, sy) or same(ex, ey):
        return sp.Integer(0)
    direction = 1 if ccw else -1

    def cross_dir(ax, ay, bx, by):
        return direction * (ax * by - ay * bx)

    if sweep_f <= 180.0 + 1e-9:
        first = _decide_sign(cross_dir(sx, sy, px, py))
        second = _decide_sign(cross_dir(px, py, ex, ey))
        if first is None or second is None:
            return None
        return sp.Integer(0) if first >= 0 and second >= 0 else sp.Integer(1)
    first = _decide_sign(cross_dir(ex, ey, px, py))
    second = _decide_sign(cross_dir(px, py, sx, sy))
    if first is None or second is None:
        return None
    in_complement = first >= 0 and second >= 0
    return sp.Integer(1) if in_complement else sp.Integer(0)


def _decide_zero(expr) -> bool | None:
    simplified = sp.simplify(sp.expand(expr))
    if simplified.is_finite is False:
        return None
    if simplified == 0 or simplified.is_zero is True:
        return True
    if simplified.is_number and simplified.is_zero is False:
        return False
    return None


def _nonnegative(expr) -> bool:
    return sp.simplify(expr).is_nonnegative is True


def _measure(name, args):
    if name == "dist":
        return _dist(_xy(args[0]), _xy(args[1]))
    if name == "ratio":
        return _dist(_xy(args[0]), _xy(args[1])) / _dist(_xy(args[2]), _xy(args[3]))
    if name == "x":
        return _xy(args[0])[0]
    if name == "y":
        return _xy(args[0])[1]
    if name == "area":
        poly = args[0]
        if not isinstance(poly, _ExactObject) or "pts" not in poly.state:
            raise _Unavailable("area needs a polygon")
        pts = poly.state["pts"]
        total = 0
        for i, p in enumerate(pts):
            q = pts[(i + 1) % len(pts)]
            total += p[0] * q[1] - q[0] * p[1]
        return sp.Abs(total) / 2
    if name == "ang":
        a, b, c = (_xy(item) for item in args)
        u = (a[0] - b[0], a[1] - b[1])
        v = (c[0] - b[0], c[1] - b[1])
        dot = u[0] * v[0] + u[1] * v[1]
        # The relation language reports angles in degrees.
        angle = sp.acos(dot / sp.sqrt(_d2(a, b) * _d2(c, b)))
        return sp.simplify(angle * 180 / sp.pi)
    raise _Unavailable(f"{name!r} is not a supported measurement")


def _predicate(name, args):
    if name == "collinear":
        a, b, c = (_xy(item) for item in args)
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if name == "concyclic":
        pts = [_xy(item) for item in args]
        rows = [[p[0] * p[0] + p[1] * p[1], p[0], p[1], 1] for p in pts]
        return sp.Matrix(rows).det()
    if name == "parallel":
        a1, b1 = _endpoints(args[0])
        a2, b2 = _endpoints(args[1])
        d1 = (b1[0] - a1[0], b1[1] - a1[1])
        d2 = (b2[0] - a2[0], b2[1] - a2[1])
        return d1[0] * d2[1] - d1[1] * d2[0]
    if name == "perp":
        a1, b1 = _endpoints(args[0])
        a2, b2 = _endpoints(args[1])
        d1 = (b1[0] - a1[0], b1[1] - a1[1])
        d2 = (b2[0] - a2[0], b2[1] - a2[1])
        return d1[0] * d2[0] + d1[1] * d2[1]
    if name == "equal_dist":
        return _d2(_xy(args[0]), _xy(args[1])) - _d2(_xy(args[2]), _xy(args[3]))
    if name == "midpoint":
        m, a, b = (_xy(item) for item in args)
        return (m[0] - (a[0] + b[0]) / 2) ** 2 + (m[1] - (a[1] + b[1]) / 2) ** 2
    if name == "on":
        p = _xy(args[0])
        obj = args[1]
        if not isinstance(obj, _ExactObject):
            raise _Unavailable("on needs an object")
        if (
            "center" in obj.state
            and "r" in obj.state
            and "start" in obj.state
            and "end" in obj.state
        ):
            c = obj.state["center"]
            residual = _d2(p, c) - obj.state["r"] ** 2
            decided = _decide_zero(residual)
            if decided is False:
                return sp.Integer(1)
            if decided is None:
                return None
            return _exact_arc_residual(p, obj.state)
        if "center" in obj.state and "r" in obj.state:
            c = obj.state["center"]
            return _d2(p, c) - obj.state["r"] ** 2
        if "a" in obj.state:
            a, b = obj.state["a"], obj.state["b"]
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        raise _Unavailable("on does not support this object")
    if name in ("similar", "congruent"):
        p = [_xy(item) for item in args]
        first = (_d2(p[0], p[1]), _d2(p[1], p[2]), _d2(p[2], p[0]))
        second = (_d2(p[3], p[4]), _d2(p[4], p[5]), _d2(p[5], p[3]))
        undecided = False
        for perm in permutations(range(3)):
            aligned = (second[perm[0]], second[perm[1]], second[perm[2]])
            if name == "congruent":
                expr = sum((first[i] - aligned[i]) ** 2 for i in range(3))
            else:
                expr = sum(
                    (first[i] * aligned[(i + 1) % 3] - first[(i + 1) % 3] * aligned[i]) ** 2
                    for i in range(3)
                )
            verdict = _decide_zero(expr)
            if verdict is True:
                return sp.Integer(0)
            if verdict is None:
                undecided = True
        # every correspondence could be refuted, or at least one was undecided
        return None if undecided else sp.Integer(1)
    raise _Unavailable(f"{name!r} is not a supported predicate")


def _compare(op: str, left, right):
    if left is None or right is None:
        return None
    if isinstance(left, bool) or isinstance(right, bool):
        raise _Unavailable("cannot compare booleans as numbers")
    if op in ("==", "!="):
        decided = _decide_zero(left - right)
        if decided is None and op == "==" and _nonnegative(left) and _nonnegative(right):
            decided = _decide_zero(left**2 - right**2)
        if decided is None:
            return None
        return decided if op == "==" else not decided
    gap = sp.simplify(right - left)
    if op == "<=":
        return _tri(gap.is_nonnegative)
    if op == ">=":
        return _tri((-gap).is_nonnegative)
    if op == "<":
        return _tri(gap.is_positive)
    if op == ">":
        return _tri((-gap).is_positive)
    raise _Unavailable(f"unknown comparison {op!r}")


def _eval(node, figure):
    kind = node.kind
    if kind == "num":
        return _exact_number(node.value)
    if kind == "ref":
        obj = figure.resolve(node.name)
        return _ExactObject(obj.kind, obj.state)
    if kind == "call":
        args = [_eval(item, figure) for item in node.args]
        try:
            if node.name in _PREDICATE_NAMES:
                predicate = _predicate(node.name, args)
                return None if predicate is None else _decide_zero(predicate)
            return _measure(node.name, args)
        except KeyError as exc:
            raise _Unavailable(f"{node.name} was given the wrong kind of object") from exc
    if kind == "unary":
        inner = _eval(node.args[0], figure)
        if inner is None:
            return None
        return -inner
    if kind == "binop":
        left = _eval(node.args[0], figure)
        right = _eval(node.args[1], figure)
        if left is None or right is None:
            return None
        if node.op == "+":
            return left + right
        if node.op == "-":
            return left - right
        if node.op == "*":
            return left * right
        if node.op == "/":
            return left / right
        if node.op == "^":
            return left**right
        raise _Unavailable(f"unknown operator {node.op!r}")
    if kind == "compare":
        left = _eval(node.args[0], figure)
        right = _eval(node.args[1], figure)
        return _compare(node.op, left, right)
    if kind == "boolop":
        left = _eval(node.args[0], figure)
        right = _eval(node.args[1], figure)
        if node.op == "and":
            if left is False or right is False:
                return False
            if left is None or right is None:
                return None
            return True
        if node.op == "or":
            if left is True or right is True:
                return True
            if left is None or right is None:
                return None
            return False
        raise _Unavailable(f"unknown boolean operator {node.op!r}")
    if kind == "not":
        inner = _eval(node.args[0], figure)
        return None if inner is None else not inner
    raise _Unavailable(f"cannot evaluate {kind!r} exactly")


def exact_check(figure, expr: str) -> dict:
    """Check a relation exactly at the current configuration."""
    node = parse(expr)
    try:
        value = _eval(node, figure)
    except _Unavailable as exc:
        return {"holds": None, "status": "unavailable", "detail": str(exc)}
    except GeometerError:
        raise
    except Exception as exc:  # noqa: BLE001 - report, do not crash the server
        return {"holds": None, "status": "failed", "detail": f"{type(exc).__name__}: {exc}"}

    if value is True or value is False:
        return {
            "holds": value,
            "status": "verified",
            "detail": "decided by exact simplification at the current configuration",
        }
    if isinstance(value, sp.Basic):
        decided = _decide_zero(value)
        if decided is not None:
            detail = (
                "residual simplifies to zero"
                if decided
                else "residual simplifies to a non-zero value"
            )
            return {"holds": decided, "status": "verified", "detail": detail}
    return {
        "holds": None,
        "status": "unavailable",
        "detail": "sympy could not decide the relation exactly",
    }
