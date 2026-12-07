"""Intersection operations.

Intersection state: ``{"x": float, "y": float, "branch": int}``.
"""

from __future__ import annotations

from .. import geom
from ..errors import DegenerateError
from ..registry import op


def _pt(state):
    return (state["x"], state["y"])


def _pick(points, branch):
    if not points:
        raise DegenerateError("the objects do not intersect")
    if branch < 0:
        raise DegenerateError(f"branch {branch} does not exist")
    if len(points) == 1:
        # tangent: the single point answers every branch
        return points[0]
    if branch >= len(points):
        raise DegenerateError(f"branch {branch} does not exist")
    return points[branch]


@op(
    "ix_line_line",
    family="ix",
    params=[("l1", "ref"), ("l2", "ref")],
    returns="point",
    doc="The intersection of two lines.",
)
def ix_line_line(f, args):
    l1, l2 = args["l1"].state, args["l2"].state
    p = geom.intersect_lines(
        geom.line_through(l1["a"], l1["b"]),
        geom.line_through(l2["a"], l2["b"]),
    )
    return {"x": p[0], "y": p[1], "branch": 0}


@op(
    "ix_line_circle",
    family="ix",
    params=[("line", "ref"), ("circle", "ref"), ("branch", "number")],
    returns="point",
    doc="An intersection of a line and a circle. 'branch' selects one of the "
    "two points, ordered by increasing x; a tangent line has only one point.",
    defaults={"branch": 0},
)
def ix_line_circle(f, args):
    line, circle = args["line"].state, args["circle"].state
    points = geom.circle_line_intersections(circle, line["a"], line["b"])
    p = _pick(points, int(args.get("branch", 0)))
    return {"x": p[0], "y": p[1], "branch": int(args.get("branch", 0))}


@op(
    "ix_circle_circle",
    family="ix",
    params=[("c1", "ref"), ("c2", "ref"), ("branch", "number")],
    returns="point",
    doc="An intersection of two circles. 'branch' selects one of the two points, "
    "ordered by increasing x; tangent circles have only one point.",
    defaults={"branch": 0},
)
def ix_circle_circle(f, args):
    c1, c2 = args["c1"].state, args["c2"].state
    points = geom.circle_circle_intersections(c1, c2)
    p = _pick(points, int(args.get("branch", 0)))
    return {"x": p[0], "y": p[1], "branch": int(args.get("branch", 0))}


@op(
    "ix_line_conic",
    family="ix",
    params=[("line", "ref"), ("conic", "ref"), ("branch", "number")],
    returns="point",
    doc="An intersection of a line and a conic.",
    defaults={"branch": 0},
)
def ix_line_conic(f, args):
    from .conics import conic_line_intersections

    line, conic = args["line"].state, args["conic"].state
    points = conic_line_intersections(conic, line["a"], line["b"])
    p = _pick(points, int(args.get("branch", 0)))
    return {"x": p[0], "y": p[1], "branch": int(args.get("branch", 0))}


@op(
    "ix_conic_conic",
    family="ix",
    params=[("k1", "ref"), ("k2", "ref"), ("branch", "number")],
    returns="point",
    doc="An intersection of two conics.",
    defaults={"branch": 0},
)
def ix_conic_conic(f, args):
    from .conics import conic_conic_intersections

    k1, k2 = args["k1"].state, args["k2"].state
    points = conic_conic_intersections(k1, k2)
    p = _pick(points, int(args.get("branch", 0)))
    return {"x": p[0], "y": p[1], "branch": int(args.get("branch", 0))}
