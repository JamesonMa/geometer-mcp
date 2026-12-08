"""Base object constructors.

These are pulled forward from Task 3 of the plan because the point operations
need lines, circles and arcs as inputs. The remaining line/circle operations
(parallel, perpendicular, bisectors, tangents, intersections) land in Task 3.
"""

from __future__ import annotations

from .. import geom
from ..errors import DegenerateError
from ..registry import op


def _pt(state):
    return (state["x"], state["y"])


@op(
    "ln_two_points",
    family="ln",
    params=[("a", "ref"), ("b", "ref")],
    returns="line",
    doc="The infinite line through two points.",
)
def ln_two_points(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    geom.line_through(a, b)  # rejects coincident points
    return {"a": a, "b": b}


@op(
    "seg_two_points",
    family="ln",
    params=[("a", "ref"), ("b", "ref")],
    returns="segment",
    doc="The segment joining two points.",
)
def seg_two_points(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    geom.line_through(a, b)  # rejects coincident points
    return {"a": a, "b": b}


@op(
    "ray_two_points",
    family="ln",
    params=[("a", "ref"), ("b", "ref")],
    returns="ray",
    doc="The ray starting at a and passing through b.",
)
def ray_two_points(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    geom.line_through(a, b)  # rejects coincident points
    return {"a": a, "b": b}


@op(
    "ci_center_point",
    family="ci",
    params=[("center", "ref"), ("through", "ref")],
    returns="circle",
    doc="The circle with the given centre passing through a point.",
)
def ci_center_point(f, args):
    return geom.circle_from_center(_pt(args["center"].state), _pt(args["through"].state))


@op(
    "ci_center_radius",
    family="ci",
    params=[("center", "ref"), ("r", "number")],
    returns="circle",
    doc="The circle with the given centre and radius.",
)
def ci_center_radius(f, args):
    centre = _pt(args["center"].state)
    radius = float(args["r"])
    if radius <= geom.EPS:
        raise DegenerateError("circle of zero radius")
    return {"center": centre, "r": radius}


@op(
    "ci_diameter",
    family="ci",
    params=[("a", "ref"), ("b", "ref")],
    returns="circle",
    doc="The circle having ab as a diameter.",
)
def ci_diameter(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    return {"center": geom.lerp(a, b, 0.5), "r": geom.dist(a, b) / 2}


@op(
    "ci_through3",
    family="ci",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="circle",
    doc="The circle through three points.",
)
def ci_through3(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    center = geom.circumcenter(a, b, c)
    return {"center": center, "r": geom.dist(center, a)}


@op(
    "arc_three_points",
    family="ci",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="arc",
    doc="The arc from a to c that passes through b.",
)
def arc_three_points(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    center = geom.circumcenter(a, b, c)
    r = geom.dist(center, a)
    a0 = geom.angle_of(a, center)
    a1 = geom.angle_of(b, center)
    a2 = geom.angle_of(c, center)

    # the arc must contain b: sweep counterclockwise from a to c if b lies on it
    sweep_ccw = geom.ccw_sweep(a0, a2)
    off = (a1 - a0) % 360.0
    ccw = off <= sweep_ccw + 1e-9

    if ccw:
        start, end = a0, a0 + sweep_ccw
    else:
        start, end = a0, a0 - geom.ccw_sweep(a2, a0)
    return {"center": center, "r": r, "start": start, "end": end, "ccw": ccw}


@op(
    "arc_center_angles",
    family="ci",
    params=[("center", "ref"), ("r", "number"), ("start", "number"), ("end", "number")],
    returns="arc",
    doc="An arc given by centre, radius and start/end angles in degrees.",
)
def arc_center_angles(f, args):
    center = _pt(args["center"].state)
    return {
        "center": center,
        "r": float(args["r"]),
        "start": float(args["start"]),
        "end": float(args["end"]),
        "ccw": True,
    }
