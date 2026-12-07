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
    a0 = geom.angle_of(vertex, centre)
    pts = []
    for i in range(n):
        ang = a0 + 360.0 * i / n
        pts.append(geom.point_at_angle(centre, r, ang))
    return {"pts": pts}
