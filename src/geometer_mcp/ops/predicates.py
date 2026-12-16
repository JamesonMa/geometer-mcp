"""Predicate operations.

Every predicate returns the state ``{"holds": bool, "margin": float}``. The
margin is the signed distance from the truth: zero means exactly satisfied,
negative means how far off it is.
"""

from __future__ import annotations

from .. import geom
from ..errors import DegenerateError
from ..registry import op
from ..rel.evaluate import PREDICATE_FNS


def _pt(state):
    if "x" not in state:
        raise DegenerateError("expected a point")
    return (state["x"], state["y"])


def _result(holds: bool, margin: float) -> dict:
    return {"holds": bool(holds), "margin": float(margin)}


def _objects(args, names):
    return [args[n] for n in names]


@op(
    "pr_collinear",
    family="pr",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="predicate",
    doc="Whether three points are collinear.",
)
def pr_collinear(f, args):
    a, b, c = _objects(args, ("a", "b", "c"))
    holds, margin = PREDICATE_FNS["collinear"]([a, b, c])
    return _result(holds, margin)


@op(
    "pr_concyclic",
    family="pr",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("d", "ref")],
    returns="predicate",
    doc="Whether four points lie on a common circle.",
)
def pr_concyclic(f, args):
    a, b, c, d = _objects(args, ("a", "b", "c", "d"))
    holds, margin = PREDICATE_FNS["concyclic"]([a, b, c, d])
    return _result(holds, margin)


@op(
    "pr_conic",
    family="pr",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("d", "ref")],
    returns="predicate",
    doc="Whether four points lie on a common conic.",
)
def pr_conic(f, args):
    a, b, c, d = _objects(args, ("a", "b", "c", "d"))
    # any four points in general position lie on a conic, so the test is that
    # no three are collinear
    for trio in ((a, b, c), (a, b, d), (a, c, d), (b, c, d)):
        holds, _margin = PREDICATE_FNS["collinear"](list(trio))
        if holds:
            return _result(False, -1.0)
    return _result(True, 0.0)


@op(
    "pr_parallel",
    family="pr",
    params=[("l1", "ref"), ("l2", "ref")],
    returns="predicate",
    doc="Whether two lines are parallel.",
)
def pr_parallel(f, args):
    l1, l2 = _objects(args, ("l1", "l2"))
    holds, margin = PREDICATE_FNS["parallel"]([l1, l2])
    return _result(holds, margin)


@op(
    "pr_perpendicular",
    family="pr",
    params=[("l1", "ref"), ("l2", "ref")],
    returns="predicate",
    doc="Whether two lines are perpendicular.",
)
def pr_perpendicular(f, args):
    l1, l2 = _objects(args, ("l1", "l2"))
    holds, margin = PREDICATE_FNS["perp"]([l1, l2])
    return _result(holds, margin)


@op(
    "pr_equal_length",
    family="pr",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("d", "ref")],
    returns="predicate",
    doc="Whether two segments have the same length.",
)
def pr_equal_length(f, args):
    a, b, c, d = _objects(args, ("a", "b", "c", "d"))
    holds, margin = PREDICATE_FNS["equal_dist"]([a, b, c, d])
    return _result(holds, margin)


@op(
    "pr_equal_angle",
    family="pr",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("a2", "ref"), ("b2", "ref"), ("c2", "ref")],
    returns="predicate",
    doc="Whether two angles are equal.",
)
def pr_equal_angle(f, args):
    a, b, c, a2, b2, c2 = _objects(args, ("a", "b", "c", "a2", "b2", "c2"))
    first = geom.triangle_angles(_pt(a.state), _pt(b.state), _pt(c.state))[1]
    second = geom.triangle_angles(_pt(a2.state), _pt(b2.state), _pt(c2.state))[1]
    deviation = abs(first - second)
    return _result(deviation <= 1e-9, -deviation)


@op(
    "pr_similar",
    family="pr",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("a2", "ref"), ("b2", "ref"), ("c2", "ref")],
    returns="predicate",
    doc="Whether two triangles are similar.",
)
def pr_similar(f, args):
    a, b, c, a2, b2, c2 = _objects(args, ("a", "b", "c", "a2", "b2", "c2"))
    holds, margin = PREDICATE_FNS["similar"]([a, b, c, a2, b2, c2])
    return _result(holds, margin)


@op(
    "pr_congruent",
    family="pr",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("a2", "ref"), ("b2", "ref"), ("c2", "ref")],
    returns="predicate",
    doc="Whether two triangles are congruent.",
)
def pr_congruent(f, args):
    a, b, c, a2, b2, c2 = _objects(args, ("a", "b", "c", "a2", "b2", "c2"))
    holds, margin = PREDICATE_FNS["congruent"]([a, b, c, a2, b2, c2])
    return _result(holds, margin)


@op(
    "pr_midpoint",
    family="pr",
    params=[("m", "ref"), ("a", "ref"), ("b", "ref")],
    returns="predicate",
    doc="Whether m is the midpoint of ab.",
)
def pr_midpoint(f, args):
    m, a, b = _objects(args, ("m", "a", "b"))
    holds, margin = PREDICATE_FNS["midpoint"]([m, a, b])
    return _result(holds, margin)


@op(
    "pr_on",
    family="pr",
    params=[("p", "ref"), ("obj", "ref")],
    returns="predicate",
    doc="Whether a point lies on a line or a circle.",
)
def pr_on(f, args):
    p, obj = _objects(args, ("p", "obj"))
    holds, margin = PREDICATE_FNS["on"]([p, obj])
    return _result(holds, margin)


@op(
    "pr_tangent",
    family="pr",
    params=[("line", "ref"), ("circle", "ref")],
    returns="predicate",
    doc="Whether a line is tangent to a circle.",
)
def pr_tangent(f, args):
    line, circle = _objects(args, ("line", "circle"))
    st = line.state
    cst = circle.state
    d = geom.sub(st["b"], st["a"])
    n = geom.norm(d)
    if n <= geom.EPS:
        raise DegenerateError("the line has no direction")
    normal = geom.scale(geom.perp(geom.scale(d, 1 / n)), 1)
    distance = abs(geom.dot(normal, geom.sub(st["a"], cst["center"])))
    deviation = abs(distance - cst["r"])
    return _result(deviation <= 1e-9, -deviation)


@op(
    "pr_concurrent",
    family="pr",
    params=[("l1", "ref"), ("l2", "ref"), ("l3", "ref")],
    returns="predicate",
    doc="Whether three lines meet at a single point.",
)
def pr_concurrent(f, args):
    l1, l2, l3 = _objects(args, ("l1", "l2", "l3"))
    try:
        p = geom.intersect_lines(
            geom.line_through(l1.state["a"], l1.state["b"]),
            geom.line_through(l2.state["a"], l2.state["b"]),
        )
    except DegenerateError:
        return _result(False, -1.0)
    deviation = geom.dist(p, geom.project_point(p, l3.state["a"], l3.state["b"]))
    return _result(deviation <= 1e-9, -deviation)


@op(
    "pr_harmonic",
    family="pr",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("d", "ref")],
    returns="predicate",
    doc="Whether four collinear points form a harmonic range: (a, b; c, d) = -1.",
)
def pr_harmonic(f, args):
    a, b, c, d = _objects(args, ("a", "b", "c", "d"))
    pa, pb, pc, pd = (_pt(o.state) for o in (a, b, c, d))
    if (
        geom.dist(pa, pb) <= geom.EPS
        or not geom.collinear(pa, pb, pc)
        or not geom.collinear(pa, pb, pd)
    ):
        return _result(False, -1.0)

    def signed(x, y, z):
        return (x[0] - y[0]) * (z[0] - y[0]) + (x[1] - y[1]) * (z[1] - y[1])

    denom_c = signed(pc, pb, pa)
    denom_d = signed(pd, pb, pa)
    if abs(denom_c) <= geom.EPS or abs(denom_d) <= geom.EPS:
        return _result(False, -1.0)
    ratio = (signed(pc, pa, pb) / denom_c) / (signed(pd, pa, pb) / denom_d)
    deviation = abs(ratio + 1.0)
    return _result(deviation <= 1e-9, -deviation)


@op(
    "pr_between",
    family="pr",
    params=[("p", "ref"), ("a", "ref"), ("b", "ref")],
    returns="predicate",
    doc="Whether a point lies between two others on their line.",
)
def pr_between(f, args):
    p, a, b = _objects(args, ("p", "a", "b"))
    pp, pa, pb = (_pt(o.state) for o in (p, a, b))
    d = geom.sub(pb, pa)
    denom = geom.dot(d, d)
    if denom <= geom.EPS:
        raise DegenerateError("the two points coincide")
    t = geom.dot(geom.sub(pp, pa), d) / denom
    # the point must lie on the line as well as between the endpoints
    offset = geom.dist(pp, geom.project_point(pp, pa, pb))
    outside = 0.0 if 0.0 <= t <= 1.0 else min(abs(t), abs(t - 1.0))
    scale = max(1.0, geom.dist(pa, pb))
    deviation = max(outside, offset / scale)
    return _result(deviation <= 1e-9, -deviation)


def _segment_distance(p, a, b):
    d = (b[0] - a[0], b[1] - a[1])
    denom = d[0] * d[0] + d[1] * d[1]
    if denom <= geom.EPS * geom.EPS:
        return geom.dist(p, a)
    t = ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / denom
    t = max(0.0, min(1.0, t))
    foot = (a[0] + t * d[0], a[1] + t * d[1])
    return geom.dist(p, foot)


@op(
    "pr_inside",
    family="pr",
    params=[("p", "ref"), ("poly", "pointlist")],
    returns="predicate",
    doc="Whether a point lies inside a polygon.",
)
def pr_inside(f, args):
    p = args["p"]
    poly = args["poly"]
    pp = _pt(p.state)
    pts = []
    for obj in poly:
        pts.append(_pt(obj.state))
    if len(pts) < 3:
        raise DegenerateError("a polygon needs at least three points")

    # a point is inside a convex polygon when it is on the same side of every
    # edge; for a general polygon, use the even-odd crossing rule
    inside = False
    n = len(pts)
    edge_distance = float("inf")
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        edge_distance = min(edge_distance, _segment_distance(pp, a, b))
        if (a[1] > pp[1]) != (b[1] > pp[1]):
            x_cross = a[0] + (pp[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if pp[0] < x_cross:
                inside = not inside
    if edge_distance <= 1e-9:
        return _result(True, 0.0)
    if inside:
        return _result(True, 0.0)
    return _result(False, -edge_distance)
