"""Conics as dense sampled polylines plus their implicit coefficients.

Every conic state carries ``coeffs = (A, B, C, D, E, F)`` for
``Ax^2 + Bxy + Cy^2 + Dx + Ey + F = 0`` and ``branches``: one or two ordered
polylines for rendering and intersection.
"""

from __future__ import annotations

import math
from itertools import pairwise

import numpy as np

from .. import geom
from ..errors import DegenerateError
from ..registry import op

SAMPLE_COUNT = 360


def _pt(obj):
    st = obj.state
    if "x" not in st:
        raise DegenerateError(f"{obj.id} is not a point")
    return st["x"], st["y"]


def _solve_quadratic(a, b, c):
    scale = abs(a) + abs(b) + abs(c) + 1.0
    if abs(a) <= 1e-14 * scale:
        if abs(b) <= 1e-14 * scale:
            return []
        return [-c / b]
    discriminant = b * b - 4.0 * a * c
    tolerance = 1e-12 * (b * b + abs(4.0 * a * c) + 1.0)
    if discriminant < -tolerance:
        return []
    discriminant = max(discriminant, 0.0)
    root = math.sqrt(discriminant)
    return [(-b - root) / (2.0 * a), (-b + root) / (2.0 * a)]


def _xscan(coeffs, xmin, xmax, count=400):
    """Sample an implicit conic by solving for y at each x."""
    a, b, c, d, e, f = coeffs
    branches: dict[int, list[tuple[float, float]]] = {}
    for i in range(count + 1):
        x = xmin + (xmax - xmin) * i / count
        ys = _solve_quadratic(c, b * x + e, a * x * x + d * x + f)
        for index, y in enumerate(sorted(ys)):
            branches.setdefault(index, []).append((x, y))
    return [branches[key] for key in sorted(branches)]


def _conic_state(coeffs, kind, branches, centre=None, foci=None, params=None):
    coeffs = tuple(float(value) for value in coeffs)
    samples = [point for branch in branches for point in branch]
    return {
        "kind": kind,
        "coeffs": coeffs,
        "center": centre,
        "foci": foci or [],
        "params": params or {},
        "branches": branches,
        "samples": samples,
    }


def _central_coefficients(centre, a, b, ellipse):
    cx, cy = centre
    big = 1.0 / (a * a)
    small = (1.0 if ellipse else -1.0) / (b * b)
    return (
        big,
        0.0,
        small,
        -2.0 * big * cx,
        -2.0 * small * cy,
        big * cx * cx + small * cy * cy - 1.0,
    )


@op(
    "cn_ellipse",
    family="cn",
    params=[("center", "ref"), ("a", "number"), ("b", "number")],
    returns="conic",
    doc="An axis-aligned ellipse with the given centre and semi-axes a and b.",
)
def cn_ellipse(f, args):
    centre = _pt(args["center"])
    a, b = float(args["a"]), float(args["b"])
    if a <= geom.EPS or b <= geom.EPS:
        raise DegenerateError("ellipse semi-axes must be positive")
    coeffs = _central_coefficients(centre, a, b, True)
    theta = np.linspace(0.0, 2.0 * math.pi, SAMPLE_COUNT, endpoint=False)
    branch = [
        (centre[0] + a * math.cos(t), centre[1] + b * math.sin(t)) for t in theta
    ]
    cx, cy = centre
    if a >= b:
        c = math.sqrt(a * a - b * b)
        foci = [(cx - c, cy), (cx + c, cy)]
    else:
        c = math.sqrt(b * b - a * a)
        foci = [(cx, cy - c), (cx, cy + c)]
    return _conic_state(
        coeffs, "ellipse", [branch], centre=centre, foci=foci, params={"a": a, "b": b}
    )


@op(
    "cn_hyperbola",
    family="cn",
    params=[("center", "ref"), ("a", "number"), ("b", "number")],
    returns="conic",
    doc="An axis-aligned hyperbola with the given centre and semi-axes a and b.",
)
def cn_hyperbola(f, args):
    centre = _pt(args["center"])
    a, b = float(args["a"]), float(args["b"])
    if a <= geom.EPS or b <= geom.EPS:
        raise DegenerateError("hyperbola semi-axes must be positive")
    coeffs = _central_coefficients(centre, a, b, False)
    t = np.linspace(-2.5, 2.5, 160)
    right = [
        (centre[0] + a * math.cosh(v), centre[1] + b * math.sinh(v)) for v in t
    ]
    left = [
        (centre[0] - a * math.cosh(v), centre[1] + b * math.sinh(v)) for v in t
    ]
    c = math.sqrt(a * a + b * b)
    foci = [(centre[0] - c, centre[1]), (centre[0] + c, centre[1])]
    return _conic_state(
        coeffs, "hyperbola", [left, right], centre=centre, foci=foci, params={"a": a, "b": b}
    )


@op(
    "cn_parabola",
    family="cn",
    params=[("focus", "ref"), ("directrix", "ref")],
    returns="conic",
    doc="The parabola of points equidistant from a focus and a directrix line.",
)
def cn_parabola(f, args):
    focus = _pt(args["focus"])
    line = args["directrix"].state
    a, b = tuple(line["a"]), tuple(line["b"])
    direction = geom.sub(b, a)
    if geom.norm(direction) <= geom.EPS:
        raise DegenerateError("the directrix is degenerate")
    normal = geom.perp(geom.unit(direction))
    nx, ny = normal
    s = nx * a[0] + ny * a[1]
    fx, fy = focus
    coeffs = (
        nx * nx - 1.0,
        2.0 * nx * ny,
        ny * ny - 1.0,
        -2.0 * s * nx + 2.0 * fx,
        -2.0 * s * ny + 2.0 * fy,
        s * s - fx * fx - fy * fy,
    )
    distance = geom.dist_to_line(focus, a, b)
    if distance <= geom.EPS:
        raise DegenerateError("the focus lies on the directrix")
    reach = max(5.0, 4.0 * distance)
    branches = _xscan(coeffs, fx - reach, fx + reach)
    if not branches:
        raise DegenerateError("could not sample the parabola")
    return _conic_state(
        coeffs, "parabola", branches, params={"focus": focus, "directrix": (a, b)}
    )


@op(
    "cn_through5",
    family="cn",
    params=[("points", "pointlist")],
    returns="conic",
    doc="The conic through five points, found as the null vector of the "
    "5 x 6 coefficient matrix.",
)
def cn_through5(f, args):
    ids = args["points"]
    if len(ids) != 5:
        raise DegenerateError("cn_through5 needs exactly five points")
    points = [_pt(f.resolve(ref)) for ref in ids]
    rows = [[x * x, x * y, y * y, x, y, 1.0] for x, y in points]
    _, singular, vt = np.linalg.svd(np.asarray(rows, dtype=float))
    # For a 5 x 6 matrix the null vector is the last row of V. The singular
    # values only span the row space, so a rank below five shows up as a zero
    # at the end of the list.
    if singular[-1] <= 1e-9 * max(singular[0], 1.0):
        raise DegenerateError("the five points do not determine a conic")
    coeffs = vt[-1]
    if max(abs(coeffs[0]), abs(coeffs[1]), abs(coeffs[2])) <= 1e-12:
        raise DegenerateError("the five points lie on a degenerate conic")
    scale = max(abs(value) for value in coeffs)
    coeffs = tuple(value / scale for value in coeffs)

    aa, bb, cc, dd, ee, ff = coeffs
    matrix = np.array(
        [[aa, bb / 2.0, dd / 2.0], [bb / 2.0, cc, ee / 2.0], [dd / 2.0, ee / 2.0, ff]],
        dtype=float,
    )
    if abs(float(np.linalg.det(matrix))) <= 1e-9:
        raise DegenerateError("the five points determine a degenerate conic")
    discriminant = bb * bb - 4.0 * aa * cc
    tolerance = 1e-9 * (aa * aa + bb * bb + cc * cc + 1.0)
    if discriminant < -tolerance:
        kind = "ellipse"
    elif discriminant > tolerance:
        kind = "hyperbola"
    else:
        kind = "parabola"

    centre = None
    if abs(discriminant) > tolerance:
        dd, ee = coeffs[3], coeffs[4]
        centre = ((2.0 * cc * dd - bb * ee) / discriminant,
                  (2.0 * aa * ee - bb * dd) / discriminant)

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    branches = _xscan(coeffs, min(xs) - span, max(xs) + span)
    if not branches:
        raise DegenerateError("could not sample the conic")
    return _conic_state(coeffs, kind, branches, centre=centre)


@op(
    "cn_center",
    family="cn",
    params=[("conic", "ref")],
    returns="point",
    doc="The centre of a central conic. A parabola has no finite centre.",
)
def cn_center(f, args):
    a, b, c, d, e, _f = args["conic"].state["coeffs"]
    determinant = b * b - 4.0 * a * c
    tolerance = 1e-9 * (a * a + b * b + c * c + 1.0)
    if abs(determinant) <= tolerance:
        raise DegenerateError("a parabola has no finite centre")
    return {
        "x": (2.0 * c * d - b * e) / determinant,
        "y": (2.0 * a * e - b * d) / determinant,
    }


@op(
    "cn_tangent_at",
    family="cn",
    params=[("conic", "ref"), ("point", "ref")],
    returns="line",
    doc="The tangent to a conic at a point on it.",
)
def cn_tangent_at(f, args):
    coeffs = args["conic"].state["coeffs"]
    a, b, c, d, e, _f = coeffs
    point = _pt(args["point"])
    x, y = point
    value = a * x * x + b * x * y + c * y * y + d * x + e * y + coeffs[5]
    scale = max(1.0, abs(x), abs(y))
    if abs(value) > 1e-6 * scale * scale:
        raise DegenerateError("the point is not on the conic")
    gx = 2.0 * a * x + b * y + d
    gy = b * x + 2.0 * c * y + e
    if math.hypot(gx, gy) <= 1e-12:
        raise DegenerateError("the tangent is undefined at a singular point")
    direction = (-gy, gx)
    return {"a": point, "b": (x + direction[0], y + direction[1])}


@op(
    "cn_intersections",
    family="cn",
    params=[("c1", "ref"), ("c2", "ref")],
    returns="point_list",
    doc="All intersection points of two conics (numerically refined).",
)
def cn_intersections(f, args):
    points = conic_conic_intersections(args["c1"].state, args["c2"].state)
    return {"points": points}


# ---- helpers used by the intersection family ---------------------------


def conic_line_intersections(conic, a, b):
    """Intersections of the line through a, b with the conic state."""
    coeffs = conic["coeffs"]
    aa, bb, cc, dd, ee, ff = coeffs
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    quad = aa * dx * dx + bb * dx * dy + cc * dy * dy
    linear = (
        2.0 * aa * ax * dx
        + bb * (ax * dy + ay * dx)
        + 2.0 * cc * ay * dy
        + dd * dx
        + ee * dy
    )
    constant = (
        aa * ax * ax + bb * ax * ay + cc * ay * ay + dd * ax + ee * ay + ff
    )
    roots = _solve_quadratic(quad, linear, constant)
    points = [(ax + t * dx, ay + t * dy) for t in roots]
    if not points:
        raise DegenerateError("the line misses the conic")
    return sorted(points)


def _value_and_gradient(coeffs, x, y):
    aa, bb, cc, dd, ee, ff = coeffs
    value = aa * x * x + bb * x * y + cc * y * y + dd * x + ee * y + ff
    return value, 2.0 * aa * x + bb * y + dd, bb * x + 2.0 * cc * y + ee


def _refine(point, first, second):
    x, y = point
    for _ in range(30):
        f1, g1x, g1y = _value_and_gradient(first, x, y)
        f2, g2x, g2y = _value_and_gradient(second, x, y)
        determinant = g1x * g2y - g1y * g2x
        if abs(determinant) <= 1e-15:
            break
        dx = (-f1 * g2y + g1y * f2) / determinant
        dy = (-g1x * f2 + f1 * g2x) / determinant
        x += dx
        y += dy
        if abs(dx) + abs(dy) <= 1e-14:
            break
    return x, y


def _normalised_coeffs(coeffs):
    scale = max(abs(float(value)) for value in coeffs)
    if scale == 0.0:
        return None
    vector = [float(value) / scale for value in coeffs]
    largest = max(range(len(vector)), key=lambda index: abs(vector[index]))
    if vector[largest] < 0:
        vector = [-value for value in vector]
    return vector


def conic_conic_intersections(first, second):
    """All intersections of two conic states, refined by Newton's method."""
    coeffs1 = first["coeffs"]
    coeffs2 = second["coeffs"]
    norm1 = _normalised_coeffs(coeffs1)
    norm2 = _normalised_coeffs(coeffs2)
    if (
        norm1 is not None
        and norm2 is not None
        and max(abs(a - b) for a, b in zip(norm1, norm2)) <= 1e-9
    ):
        raise DegenerateError("the conics coincide")
    candidates: list[tuple[float, float]] = []
    for branch in first["branches"]:
        for p, q in pairwise(branch):
            dx, dy = q[0] - p[0], q[1] - p[1]
            aa, bb, cc, dd, ee, ff = coeffs2
            quad = aa * dx * dx + bb * dx * dy + cc * dy * dy
            linear = (
                2.0 * aa * p[0] * dx
                + bb * (p[0] * dy + p[1] * dx)
                + 2.0 * cc * p[1] * dy
                + dd * dx
                + ee * dy
            )
            constant = (
                aa * p[0] * p[0]
                + bb * p[0] * p[1]
                + cc * p[1] * p[1]
                + dd * p[0]
                + ee * p[1]
                + ff
            )
            for t in _solve_quadratic(quad, linear, constant):
                if -1e-9 <= t <= 1.0 + 1e-9:
                    candidates.append((p[0] + t * dx, p[1] + t * dy))

    scale = 1.0
    for _, (x, y) in enumerate(candidates):
        scale = max(scale, abs(x), abs(y))
    tolerance = 1e-6 * scale * scale

    found: list[tuple[float, float]] = []
    for candidate in candidates:
        x, y = _refine(candidate, coeffs1, coeffs2)
        f1, _, _ = _value_and_gradient(coeffs1, x, y)
        f2, _, _ = _value_and_gradient(coeffs2, x, y)
        local = max(1.0, abs(x), abs(y))
        if abs(f1) > 1e-6 * local * local or abs(f2) > 1e-6 * local * local:
            continue
        if any(math.hypot(x - px, y - py) <= tolerance for px, py in found):
            continue
        found.append((x, y))
    return sorted(found)
