"""Line, segment, ray and vector operations.

Line state: ``{"a": (x, y), "b": (x, y)}`` — two defining points.
"""

from __future__ import annotations

from .. import geom
from ..errors import DegenerateError
from ..registry import op


def _pt(state):
    return (state["x"], state["y"])


def _line(a, b):
    return {"a": a, "b": b}


@op(
    "ln_parallel",
    family="ln",
    params=[("through", "ref"), ("line", "ref")],
    returns="line",
    doc="The line through a point parallel to another line.",
)
def ln_parallel(f, args):
    p = _pt(args["through"].state)
    line = args["line"].state
    return geom.parallel_line_through(p, line["a"], line["b"])


@op(
    "ln_perpendicular",
    family="ln",
    params=[("through", "ref"), ("line", "ref")],
    returns="line",
    doc="The line through a point perpendicular to another line.",
)
def ln_perpendicular(f, args):
    p = _pt(args["through"].state)
    line = args["line"].state
    return geom.perpendicular_line_through(p, line["a"], line["b"])


@op(
    "ln_perp_bisector",
    family="ln",
    params=[("a", "ref"), ("b", "ref")],
    returns="line",
    doc="The perpendicular bisector of segment ab.",
)
def ln_perp_bisector(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    return geom.perpendicular_bisector(a, b)


@op(
    "ln_angle_bisector",
    family="ln",
    params=[("vertex", "ref"), ("a", "ref"), ("c", "ref")],
    returns="line",
    doc="The internal bisector of angle abc, where b is the vertex.",
)
def ln_angle_bisector(f, args):
    vertex = _pt(args["vertex"].state)
    a, c = _pt(args["a"].state), _pt(args["c"].state)
    return geom.angle_bisector_lines(vertex, a, c, external=False)


@op(
    "ln_angle_bisector_ext",
    family="ln",
    params=[("vertex", "ref"), ("a", "ref"), ("c", "ref")],
    returns="line",
    doc="The external bisector of angle abc, where b is the vertex.",
)
def ln_angle_bisector_ext(f, args):
    vertex = _pt(args["vertex"].state)
    a, c = _pt(args["a"].state), _pt(args["c"].state)
    return geom.angle_bisector_lines(vertex, a, c, external=True)


@op(
    "ln_at_angle",
    family="ln",
    params=[("through", "ref"), ("angle", "number")],
    returns="line",
    doc="The line through a point making the given angle in degrees with the "
    "positive x-axis.",
)
def ln_at_angle(f, args):
    p = _pt(args["through"].state)
    return geom.line_at_angle(p, float(args["angle"]))


@op(
    "ln_tangent_at",
    family="ln",
    params=[("point", "ref"), ("circle", "ref")],
    returns="line",
    doc="The tangent line to a circle at a point on it.",
)
def ln_tangent_at(f, args):
    point = _pt(args["point"].state)
    circle = args["circle"].state
    return geom.tangent_at(circle, point)


@op(
    "ln_tangents_from",
    family="ln",
    params=[("p", "ref"), ("circle", "ref")],
    returns="line_list",
    doc="The two tangents from an external point to a circle.",
)
def ln_tangents_from(f, args):
    p = _pt(args["p"].state)
    circle = args["circle"].state
    return {"lines": geom.tangents_from_point(p, circle)}


@op(
    "ln_common_tangents",
    family="ln",
    params=[("c1", "ref"), ("c2", "ref")],
    returns="line_list",
    doc="The common tangents of two disjoint circles.",
)
def ln_common_tangents(f, args):
    c1, c2 = args["c1"].state, args["c2"].state
    return {"lines": geom.common_tangents(c1, c2)}


@op(
    "ln_radical_axis",
    family="ln",
    params=[("c1", "ref"), ("c2", "ref")],
    returns="line",
    doc="The radical axis of two circles: the line of equal power.",
)
def ln_radical_axis(f, args):
    c1, c2 = args["c1"].state, args["c2"].state
    return geom.radical_axis(c1, c2)


@op(
    "ln_centers",
    family="ln",
    params=[("c1", "ref"), ("c2", "ref")],
    returns="line",
    doc="The line through the centres of two circles.",
)
def ln_centers(f, args):
    c1, c2 = args["c1"].state, args["c2"].state
    a, b = c1["center"], c2["center"]
    scale = max(float(c1["r"]), float(c2["r"]), geom.dist(a, b), 1e-300)
    if geom.dist(a, b) <= geom.REL_EPS * scale:
        raise DegenerateError("concentric circles have no line of centres")
    return _line(a, b)


@op(
    "ln_polar",
    family="ln",
    params=[("point", "ref"), ("circle", "ref")],
    returns="line",
    doc="The polar line of a point with respect to a circle.",
)
def ln_polar(f, args):
    point = _pt(args["point"].state)
    circle = args["circle"].state
    return geom.polar_of_point(circle, point)


@op(
    "vec_two_points",
    family="ln",
    params=[("a", "ref"), ("b", "ref")],
    returns="vector",
    doc="The vector from a to b.",
)
def vec_two_points(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    return {"x": b[0] - a[0], "y": b[1] - a[1], "a": a, "b": b}
