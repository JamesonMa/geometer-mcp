"""Circle and arc operations.

Circle state: ``{"center": (x, y), "r": float}``.
Arc state: ``{"center": (x, y), "r": float, "start": deg, "end": deg, "ccw": bool}``.
"""

from __future__ import annotations

from .. import geom
from ..errors import DegenerateError
from ..registry import op


def _pt(state):
    return (state["x"], state["y"])


@op(
    "ci_incircle",
    family="ci",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="circle",
    doc="The incircle of triangle abc.",
)
def ci_incircle(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return geom.incircle(a, b, c)


@op(
    "ci_excircle",
    family="ci",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("which", "string")],
    returns="circle",
    doc="The excircle of triangle abc opposite the vertex named by 'which' "
    "('A', 'B' or 'C').",
    defaults={"which": "A"},
)
def ci_excircle(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    which = str(args.get("which", "A")).upper()
    return geom.excircle(a, b, c, which)


@op(
    "ci_nine_point",
    family="ci",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="circle",
    doc="The nine-point circle of triangle abc.",
)
def ci_nine_point(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return geom.nine_point_circle(a, b, c)


@op(
    "ci_apollonius",
    family="ci",
    params=[("a", "ref"), ("b", "ref"), ("ratio", "number")],
    returns="circle",
    doc="The Apollonius circle: the locus of points P with PA / PB = ratio.",
)
def ci_apollonius(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    return geom.apollonius_circle(a, b, float(args["ratio"]))


@op(
    "ci_inverse",
    family="ci",
    params=[("circle", "ref"), ("center", "ref"), ("r", "number")],
    returns="circle",
    doc="The image of a circle under inversion in the circle of the given "
    "centre and radius.",
)
def ci_inverse(f, args):
    circle = args["circle"].state
    center = _pt(args["center"].state)
    return geom.inverse_circle(circle, center, float(args["r"]))


@op(
    "ci_tangent_two_lines",
    family="ci",
    params=[("l1", "ref"), ("l2", "ref"), ("through", "ref")],
    returns="circle",
    doc="A circle tangent to two lines and passing through a given point.",
)
def ci_tangent_two_lines(f, args):
    l1, l2 = args["l1"].state, args["l2"].state
    through = _pt(args["through"].state)
    return geom.circle_tangent_to_two_lines(l1, l2, through)


@op(
    "ci_semicircle",
    family="ci",
    params=[("a", "ref"), ("b", "ref")],
    returns="arc",
    doc="The semicircle with ab as a diameter.",
)
def ci_semicircle(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    center = geom.lerp(a, b, 0.5)
    r = geom.dist(a, b) / 2.0
    return geom.arc_state(
        center, r, geom.angle_of(a, center), geom.angle_of(b, center), ccw=True
    )


@op(
    "semicircle",
    family="ci",
    params=[("a", "ref"), ("b", "ref")],
    returns="arc",
    doc="The semicircle with ab as a diameter (the spec's spelling; "
    "ci_semicircle is the legacy alias).",
)
def semicircle(f, args):
    return ci_semicircle(f, args)


@op(
    "arc_minor",
    family="ci",
    params=[("circle", "ref"), ("a", "ref"), ("b", "ref")],
    returns="arc",
    doc="The minor arc of a circle between two points.",
)
def arc_minor(f, args):
    circle = args["circle"].state
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    center = circle["center"]
    r = float(circle["r"])
    if geom.dist(a, b) <= geom.REL_EPS * max(r, 1.0):
        raise DegenerateError("arc endpoints must be distinct")
    a0 = geom.angle_of(a, center)
    a1 = geom.angle_of(b, center)
    sweep = geom.ccw_sweep(a0, a1)
    if sweep > 180.0:
        sweep = 360.0 - sweep
        start = a1
    else:
        start = a0
    return geom.arc_from_start_sweep(center, r, start, sweep, ccw=True)


@op(
    "arc_major",
    family="ci",
    params=[("circle", "ref"), ("a", "ref"), ("b", "ref")],
    returns="arc",
    doc="The major arc of a circle between two points.",
)
def arc_major(f, args):
    circle = args["circle"].state
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    center = circle["center"]
    r = float(circle["r"])
    if geom.dist(a, b) <= geom.REL_EPS * max(r, 1.0):
        raise DegenerateError("arc endpoints must be distinct")
    a0 = geom.angle_of(a, center)
    a1 = geom.angle_of(b, center)
    sweep = geom.ccw_sweep(a0, a1)
    if sweep <= 180.0:
        sweep = 360.0 - sweep
        start = a1
    else:
        start = a0
    return geom.arc_from_start_sweep(center, r, start, sweep, ccw=True)
