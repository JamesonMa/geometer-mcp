"""Measurement operations.

Every measurement returns the state ``{"value": float, "kind": "number"}``.
"""

from __future__ import annotations

import math

from .. import geom
from ..errors import DegenerateError
from ..registry import op


def _pt(state):
    if "x" not in state:
        raise DegenerateError("expected a point")
    return (state["x"], state["y"])


def _number(value, kind="number"):
    return {"value": float(value), "kind": kind}


@op(
    "ms_distance",
    family="ms",
    params=[("a", "ref"), ("b", "ref")],
    returns="measurement",
    doc="The distance between two points.",
)
def ms_distance(f, args):
    return _number(geom.dist(_pt(args["a"].state), _pt(args["b"].state)))


@op(
    "ms_length",
    family="ms",
    params=[("obj", "ref")],
    returns="measurement",
    doc="The length of a segment.",
)
def ms_length(f, args):
    st = args["obj"].state
    return _number(geom.dist(st["a"], st["b"]))


@op(
    "ms_perimeter",
    family="ms",
    params=[("obj", "ref")],
    returns="measurement",
    doc="The perimeter of a polygon.",
)
def ms_perimeter(f, args):
    pts = args["obj"].state["pts"]
    total = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        total += geom.dist(p, q)
    return _number(total)


@op(
    "ms_angle",
    family="ms",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="measurement",
    doc="The angle abc in degrees, measured at b.",
)
def ms_angle(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _number(geom.triangle_angles(a, b, c)[1], kind="angle")


@op(
    "ms_angle_lines",
    family="ms",
    params=[("l1", "ref"), ("l2", "ref")],
    returns="measurement",
    doc="The angle between two lines in degrees.",
)
def ms_angle_lines(f, args):
    d1 = geom.unit(geom.sub(args["l1"].state["b"], args["l1"].state["a"]))
    d2 = geom.unit(geom.sub(args["l2"].state["b"], args["l2"].state["a"]))
    cosine = max(-1.0, min(1.0, abs(geom.dot(d1, d2))))
    return _number(math.degrees(math.acos(cosine)), kind="angle")


@op(
    "ms_arc_measure",
    family="ms",
    params=[("arc", "ref")],
    returns="measurement",
    doc="The angular measure of an arc in degrees.",
)
def ms_arc_measure(f, args):
    st = args["arc"].state
    return _number(geom.arc_sweep_deg(st), kind="angle")


@op(
    "ms_arc_length",
    family="ms",
    params=[("arc", "ref")],
    returns="measurement",
    doc="The length of an arc along its circle: radius times the arc's angle "
    "in radians.",
)
def ms_arc_length(f, args):
    st = args["arc"].state
    sweep = geom.arc_sweep_deg(st)
    return _number(float(st["r"]) * math.radians(sweep))


@op(
    "ms_area",
    family="ms",
    params=[("obj", "ref")],
    returns="measurement",
    doc="The area of a polygon.",
)
def ms_area(f, args):
    pts = args["obj"].state["pts"]
    total = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        total += p[0] * q[1] - q[0] * p[1]
    return _number(abs(total) / 2.0, kind="area")


@op(
    "ms_signed_area",
    family="ms",
    params=[("obj", "ref")],
    returns="measurement",
    doc="The signed area of a polygon: positive when the vertices run "
    "counterclockwise.",
)
def ms_signed_area(f, args):
    pts = args["obj"].state["pts"]
    total = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        total += p[0] * q[1] - q[0] * p[1]
    return _number(total / 2.0, kind="area")


@op(
    "ms_sector_area",
    family="ms",
    params=[("r", "number"), ("angle", "number")],
    returns="measurement",
    doc="The area of a circular sector of the given radius and angle in degrees.",
)
def ms_sector_area(f, args):
    r = float(args["r"])
    angle = float(args["angle"])
    return _number(math.radians(angle) / 2 * r * r, kind="area")


@op(
    "ms_segment_area",
    family="ms",
    params=[("circle", "ref"), ("a", "ref"), ("b", "ref")],
    returns="measurement",
    doc="The area of the circular segment cut off by the chord ab.",
)
def ms_segment_area(f, args):
    circle = args["circle"].state
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    centre = circle["center"]
    r = circle["r"]
    ang = geom.triangle_angles(a, centre, b)[1]
    sector = math.radians(ang) / 2 * r * r
    triangle = abs(geom.cross(geom.sub(a, centre), geom.sub(b, centre))) / 2
    return _number(abs(sector - triangle), kind="area")


@op(
    "ms_radius",
    family="ms",
    params=[("circle", "ref")],
    returns="measurement",
    doc="The radius of a circle.",
)
def ms_radius(f, args):
    return _number(args["circle"].state["r"])


@op(
    "ms_diameter",
    family="ms",
    params=[("circle", "ref")],
    returns="measurement",
    doc="The diameter of a circle.",
)
def ms_diameter(f, args):
    return _number(2 * args["circle"].state["r"])


@op(
    "ms_circumference",
    family="ms",
    params=[("circle", "ref")],
    returns="measurement",
    doc="The circumference of a circle.",
)
def ms_circumference(f, args):
    return _number(2 * math.pi * args["circle"].state["r"])


@op(
    "ms_ratio",
    family="ms",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("d", "ref")],
    returns="measurement",
    doc="The ratio of the length ab to the length cd.",
)
def ms_ratio(f, args):
    a, b, c, d = (_pt(args[k].state) for k in ("a", "b", "c", "d"))
    denom = geom.dist(c, d)
    if denom <= geom.EPS:
        raise DegenerateError("the ratio has a zero denominator")
    return _number(geom.dist(a, b) / denom, kind="ratio")


@op(
    "ms_cross_ratio",
    family="ms",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("d", "ref")],
    returns="measurement",
    doc="The cross ratio (a, b; c, d) of four collinear points.",
)
def ms_cross_ratio(f, args):
    a, b, c, d = (_pt(args[k].state) for k in ("a", "b", "c", "d"))
    if geom.dist(a, b) <= geom.EPS:
        raise DegenerateError("the cross ratio is undefined for coincident points")
    bc = geom.dist(b, c)
    bd = geom.dist(b, d)
    if bc <= geom.EPS or bd <= geom.EPS:
        raise DegenerateError("the cross ratio is undefined for coincident points")
    return _number((geom.dist(a, c) / bc) / (geom.dist(a, d) / bd), kind="ratio")


@op(
    "ms_slope",
    family="ms",
    params=[("line", "ref")],
    returns="measurement",
    doc="The slope of a line.",
)
def ms_slope(f, args):
    st = args["line"].state
    dx = st["b"][0] - st["a"][0]
    if abs(dx) <= geom.EPS:
        raise DegenerateError("the line is vertical")
    return _number((st["b"][1] - st["a"][1]) / dx)


@op(
    "ms_coordinates",
    family="ms",
    params=[("p", "ref")],
    returns="measurement",
    doc="The coordinates of a point.",
)
def ms_coordinates(f, args):
    x, y = _pt(args["p"].state)
    return {"value": 0.0, "kind": "point", "x": x, "y": y}


@op(
    "ms_polar",
    family="ms",
    params=[("p", "ref")],
    returns="measurement",
    doc="The polar coordinates of a point: its distance from the origin and "
    "its angle in degrees.",
)
def ms_polar(f, args):
    x, y = _pt(args["p"].state)
    return {
        "value": math.hypot(x, y),
        "kind": "polar",
        "r": math.hypot(x, y),
        "angle": math.degrees(math.atan2(y, x)),
    }


@op(
    "ms_power",
    family="ms",
    params=[("p", "ref"), ("circle", "ref")],
    returns="measurement",
    doc="The power of a point with respect to a circle.",
)
def ms_power(f, args):
    p = _pt(args["p"].state)
    circle = args["circle"].state
    return _number(geom.dist(p, circle["center"]) ** 2 - circle["r"] ** 2)


@op(
    "ms_point_line_distance",
    family="ms",
    params=[("p", "ref"), ("line", "ref")],
    returns="measurement",
    doc="The distance from a point to a line.",
)
def ms_point_line_distance(f, args):
    p = _pt(args["p"].state)
    st = args["line"].state
    return _number(geom.dist(p, geom.project_point(p, st["a"], st["b"])))


@op(
    "ms_median",
    family="ms",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="measurement",
    doc="The length of the median from a to the midpoint of bc.",
)
def ms_median(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _number(geom.dist(a, geom.lerp(b, c, 0.5)))


@op(
    "ms_altitude",
    family="ms",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="measurement",
    doc="The length of the altitude from a to the line bc.",
)
def ms_altitude(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _number(geom.dist(a, geom.project_point(a, b, c)))


@op(
    "ms_bisector",
    family="ms",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="measurement",
    doc="The length of the internal angle bisector from a to the line bc.",
)
def ms_bisector(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    _la, lb, lc = geom.sides(a, b, c)
    # the angle bisector theorem: the bisector from a meets bc at the point
    # dividing it in the ratio AB : AC
    if lb <= geom.EPS or lc <= geom.EPS:
        raise DegenerateError("degenerate triangle")
    ratio = lc / lb
    t = ratio / (1 + ratio)
    foot = geom.lerp(b, c, t)
    return _number(geom.dist(a, foot))


@op(
    "ms_distance_point_circle",
    family="ms",
    params=[("p", "ref"), ("circle", "ref")],
    returns="measurement",
    doc="The distance from a point to the nearest point of a circle.",
)
def ms_distance_point_circle(f, args):
    p = _pt(args["p"].state)
    circle = args["circle"].state
    return _number(abs(geom.dist(p, circle["center"]) - circle["r"]))
