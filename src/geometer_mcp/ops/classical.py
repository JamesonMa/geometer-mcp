"""Classical constructions: Euler line, Simson line, Miquel point, spiral
centre."""

from __future__ import annotations

from .. import geom
from ..errors import DegenerateError
from ..registry import op


def _pt(obj):
    st = obj.state
    if "x" not in st:
        raise DegenerateError(f"{obj.id} is not a point")
    return st["x"], st["y"]


def _triangle(args):
    a = _pt(args["a"])
    b = _pt(args["b"])
    c = _pt(args["c"])
    sizes = geom.sides(a, b, c)
    if min(sizes) <= geom.REL_EPS * max(max(sizes), 1.0):
        raise DegenerateError("degenerate triangle")
    return a, b, c


@op(
    "cl_euler_line",
    family="cl",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="line",
    doc="The Euler line of triangle abc: the line through its centroid and "
    "orthocentre, which also contains the circumcentre.",
)
def cl_euler_line(f, args):
    a, b, c = _triangle(args)
    g = geom.centroid(a, b, c)
    h = geom.orthocenter(a, b, c)
    scale = max(max(geom.sides(a, b, c)), 1.0)
    if geom.dist(g, h) <= geom.REL_EPS * scale:
        raise DegenerateError("an equilateral triangle has no Euler line")
    return {"a": g, "b": h}


@op(
    "cl_simson_line",
    family="cl",
    params=[("p", "ref"), ("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="line",
    doc="The Simson line of a point on the circumcircle of triangle abc: the "
    "line containing the three perpendicular feet. A point off the circle "
    "raises a degenerate error.",
)
def cl_simson_line(f, args):
    p = _pt(args["p"])
    a, b, c = _triangle(args)
    feet = [
        geom.project_point(p, b, c),
        geom.project_point(p, c, a),
        geom.project_point(p, a, b),
    ]
    scale = max(max(geom.sides(a, b, c)), 1.0)
    base = geom.dist(feet[0], feet[1])
    if base <= geom.REL_EPS * scale:
        raise DegenerateError("the point is a vertex; the Simson line is undefined")
    deviation = abs(geom.cross(geom.sub(feet[1], feet[0]), geom.sub(feet[2], feet[0]))) / base
    if deviation > 1e-7 * scale:
        raise DegenerateError("the point is not on the circumcircle")
    return {"a": feet[0], "b": feet[1]}


@op(
    "cl_miquel_point",
    family="cl",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("d", "ref")],
    returns="point",
    doc="The Miquel point of the complete quadrilateral through the four given "
    "vertices: the second intersection of the circumcircles of triangles bce "
    "and cdf, where e = ab x cd and f = bc x da.",
)
def cl_miquel_point(f, args):
    a = _pt(args["a"])
    b = _pt(args["b"])
    c = _pt(args["c"])
    d = _pt(args["d"])
    e = geom.intersect_lines(geom.line_through(a, b), geom.line_through(c, d))
    g = geom.intersect_lines(geom.line_through(b, c), geom.line_through(d, a))
    first = geom.circle_from_center(geom.circumcenter(b, c, e), b)
    second = geom.circle_from_center(geom.circumcenter(c, d, g), c)
    points = geom.circle_circle_intersections(first, second)
    scale = max(geom.dist(p, q) for p in (a, b, c, d, e, g) for q in (a, b, c, d, e, g))
    tolerance = 1e-9 * max(scale, 1.0)
    others = [q for q in points if geom.dist(q, c) > tolerance]
    if not others:
        raise DegenerateError("the quadrilateral has no second Miquel point")
    return {"x": others[0][0], "y": others[0][1]}


@op(
    "cl_spiral_center",
    family="cl",
    params=[("a", "ref"), ("b", "ref"), ("a2", "ref"), ("b2", "ref")],
    returns="point",
    doc="The centre of the direct spiral similarity mapping segment ab onto "
    "segment a2b2. A pure translation has no finite centre.",
)
def cl_spiral_center(f, args):
    a = complex(*_pt(args["a"]))
    b = complex(*_pt(args["b"]))
    a2 = complex(*_pt(args["a2"]))
    b2 = complex(*_pt(args["b2"]))
    if abs(b - a) <= geom.EPS:
        raise DegenerateError("the first segment has zero length")
    if abs(b2 - a2) <= geom.EPS:
        raise DegenerateError("the second segment has zero length")
    multiplier = (b2 - a2) / (b - a)
    if abs(multiplier - 1.0) <= 1e-12:
        raise DegenerateError("a pure translation has no finite spiral centre")
    centre = (a2 - multiplier * a) / (1.0 - multiplier)
    return {"x": centre.real, "y": centre.imag}
