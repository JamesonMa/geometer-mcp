"""Polygon operations.

Polygon state: ``{"pts": [(x, y), ...]}``.
"""

from __future__ import annotations

from .. import geom
from ..errors import DegenerateError
from ..registry import op


def _pt(state):
    return (state["x"], state["y"])


def _points(refs, figure):
    pts = []
    for ref in refs:
        obj = figure.resolve(ref)
        st = obj.state
        if "x" not in st:
            raise DegenerateError(f"{obj.id} is not a point")
        pts.append((st["x"], st["y"]))
    return pts


@op(
    "pg_points",
    family="pg",
    params=[("points", "pointlist")],
    returns="polygon",
    doc="A polygon through the given points, in order.",
)
def pg_points(f, args):
    pts = _points(args["points"], f)
    if len(pts) < 3:
        raise DegenerateError("a polygon needs at least three points")
    return {"pts": pts}


@op(
    "pg_regular",
    family="pg",
    params=[("center", "ref"), ("vertex", "ref"), ("n", "number")],
    returns="polygon",
    doc="A regular n-gon with the given centre and one vertex.",
)
def pg_regular(f, args):
    centre = _pt(args["center"].state)
    vertex = _pt(args["vertex"].state)
    n = int(args["n"])
    if n < 3:
        raise DegenerateError("a polygon needs at least three vertices")
    r = geom.dist(centre, vertex)
    if r <= geom.EPS:
        raise DegenerateError("a regular polygon needs a positive radius")
    a0 = geom.angle_of(vertex, centre)
    pts = []
    for i in range(n):
        ang = a0 + 360.0 * i / n
        pts.append(geom.point_at_angle(centre, r, ang))
    return {"pts": pts}


def _triangle(args):
    a = _pt(args["a"].state)
    b = _pt(args["b"].state)
    c = _pt(args["c"].state)
    sizes = geom.sides(a, b, c)
    if min(sizes) <= geom.REL_EPS * max(max(sizes), 1.0):
        raise DegenerateError("degenerate triangle")
    return a, b, c


@op(
    "pg_medial",
    family="pg",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="polygon",
    doc="The medial triangle: the midpoints of the sides of triangle abc.",
)
def pg_medial(f, args):
    a, b, c = _triangle(args)
    return {"pts": [geom.lerp(b, c, 0.5), geom.lerp(c, a, 0.5), geom.lerp(a, b, 0.5)]}


@op(
    "pg_orthic",
    family="pg",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="polygon",
    doc="The orthic triangle: the feet of the altitudes of triangle abc.",
)
def pg_orthic(f, args):
    a, b, c = _triangle(args)
    feet = [
        geom.project_point(a, b, c),
        geom.project_point(b, c, a),
        geom.project_point(c, a, b),
    ]
    tolerance = geom.REL_EPS * max(max(geom.sides(a, b, c)), 1.0)
    if (
        geom.dist(feet[0], feet[1]) <= tolerance
        or geom.dist(feet[1], feet[2]) <= tolerance
        or geom.dist(feet[2], feet[0]) <= tolerance
    ):
        raise DegenerateError("the orthic triangle is degenerate (right triangle?)")
    return {"pts": feet}


@op(
    "pg_intouch",
    family="pg",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="polygon",
    doc="The intouch triangle: where the incircle touches the three sides.",
)
def pg_intouch(f, args):
    a, b, c = _triangle(args)
    la, lb, lc = geom.sides(a, b, c)
    s = (la + lb + lc) / 2.0
    return {
        "pts": [
            geom.lerp(b, c, (s - lb) / la),
            geom.lerp(c, a, (s - lc) / lb),
            geom.lerp(a, b, (s - la) / lc),
        ]
    }


@op(
    "pg_excentral",
    family="pg",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="polygon",
    doc="The excentral triangle: the three excentres of triangle abc.",
)
def pg_excentral(f, args):
    a, b, c = _triangle(args)
    return {
        "pts": [
            geom.excenter(a, b, c, "A"),
            geom.excenter(a, b, c, "B"),
            geom.excenter(a, b, c, "C"),
        ]
    }


@op(
    "pg_pedal",
    family="pg",
    params=[("p", "ref"), ("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="polygon",
    doc="The pedal triangle of p with respect to triangle abc: the feet of the "
    "perpendiculars from p to the three sidelines.",
)
def pg_pedal(f, args):
    p = _pt(args["p"].state)
    a, b, c = _triangle(args)
    return {
        "pts": [
            geom.project_point(p, b, c),
            geom.project_point(p, c, a),
            geom.project_point(p, a, b),
        ]
    }


@op(
    "pg_complementary",
    family="pg",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="polygon",
    doc="The complementary triangle: the midpoints of the segments from the "
    "centroid to the three vertices.",
)
def pg_complementary(f, args):
    a, b, c = _triangle(args)
    g = geom.centroid(a, b, c)
    return {"pts": [geom.lerp(g, a, 0.5), geom.lerp(g, b, 0.5), geom.lerp(g, c, 0.5)]}


@op(
    "pg_convex_hull",
    family="pg",
    params=[("points", "pointlist")],
    returns="polygon",
    doc="The convex hull of the given points, in counter-clockwise order "
    "(monotone-chain algorithm). Interior points are dropped.",
)
def pg_convex_hull(f, args):
    pts = sorted({(float(x), float(y)) for x, y in _points(args["points"], f)})
    if len(pts) < 3:
        raise DegenerateError("a polygon needs at least three points")

    def turn(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])

    lower: list[tuple[float, float]] = []
    for p in pts:
        while len(lower) >= 2 and turn(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[tuple[float, float]] = []
    for p in reversed(pts):
        while len(upper) >= 2 and turn(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    if len(hull) < 3:
        raise DegenerateError("all points are collinear")
    return {"pts": hull}
