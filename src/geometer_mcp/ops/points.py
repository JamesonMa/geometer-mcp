"""Point operations.

Every operation returns a state dict ``{"x": float, "y": float}``.
"""

from __future__ import annotations

import math
import random

from .. import geom
from ..errors import DegenerateError
from ..registry import op


def _pt(state):
    return (state["x"], state["y"])


def _point(x, y):
    return {"x": float(x), "y": float(y)}


@op(
    "pt_free",
    family="pt",
    params=[("x", "number"), ("y", "number")],
    returns="free_point",
    doc="Create a free point parameter at (x, y).",
)
def pt_free(f, args):
    return _point(args["x"], args["y"])


@op(
    "pt_on_line",
    family="pt",
    params=[("line", "ref"), ("t", "number")],
    returns="point",
    doc="Point on a line at parameter t, where the line runs from its first "
    "defining point (t=0) to its second (t=1). t may be outside [0,1].",
)
def pt_on_line(f, args):
    line = args["line"].state
    return _point(*geom.lerp(line["a"], line["b"], float(args["t"])))


@op(
    "pt_on_segment",
    family="pt",
    params=[("seg", "ref"), ("t", "number")],
    returns="point",
    doc="Point on a segment at fraction t along it (0 <= t <= 1).",
)
def pt_on_segment(f, args):
    seg = args["seg"].state
    t = float(args["t"])
    if t < -geom.EPS or t > 1.0 + geom.EPS:
        raise DegenerateError("segment parameter t must be between 0 and 1")
    return _point(*geom.lerp(seg["a"], seg["b"], t))


@op(
    "pt_on_ray",
    family="pt",
    params=[("ray", "ref"), ("t", "number")],
    returns="point",
    doc="Point on a ray at parameter t, measured in multiples of the ray's "
    "defining vector (t >= 0).",
)
def pt_on_ray(f, args):
    ray = args["ray"].state
    t = float(args["t"])
    if t < -geom.EPS:
        raise DegenerateError("ray parameter t must be non-negative")
    return _point(*geom.lerp(ray["a"], ray["b"], t))


@op(
    "pt_on_circle",
    family="pt",
    params=[("circle", "ref"), ("angle", "number")],
    returns="point",
    doc="Point on a circle at the given angle in degrees, measured "
    "counterclockwise from the positive x-axis at the centre.",
)
def pt_on_circle(f, args):
    circle = args["circle"].state
    return _point(*geom.point_at_angle(circle["center"], circle["r"], float(args["angle"])))


@op(
    "pt_on_arc",
    family="pt",
    params=[("arc", "ref"), ("t", "number")],
    returns="point",
    doc="Point on an arc at fraction t along it (0 <= t <= 1).",
)
def pt_on_arc(f, args):
    arc = args["arc"].state
    t = float(args["t"])
    if t < -geom.EPS or t > 1.0 + geom.EPS:
        raise DegenerateError("arc parameter t must be between 0 and 1")
    return _point(*geom.arc_point(arc, t))


@op(
    "pt_arc_midpoint",
    family="pt",
    params=[("arc", "ref")],
    returns="point",
    doc="The midpoint of an arc.",
)
def pt_arc_midpoint(f, args):
    arc = args["arc"].state
    return _point(*geom.arc_point(arc, 0.5))


@op(
    "pt_midpoint",
    family="pt",
    params=[("a", "ref"), ("b", "ref")],
    returns="point",
    doc="The midpoint of segment ab.",
)
def pt_midpoint(f, args):
    return _point(*geom.lerp(_pt(args["a"].state), _pt(args["b"].state), 0.5))


@op(
    "pt_move",
    family="pt",
    params=[("p", "ref"), ("x", "number"), ("y", "number")],
    returns="free_point",
    doc="Move a free point to (x, y). This is the drag operation: every "
    "object depending on the point follows.",
    action=True,
)
def pt_move(f, args):
    target = args["p"]
    if target.op != "pt_free":
        raise DegenerateError("pt_move can only move a free point")
    f.set_params(target.id, {"x": float(args["x"]), "y": float(args["y"])})
    return target


@op(
    "pt_centroid",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The centroid of triangle abc.",
)
def pt_centroid(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _point(*geom.centroid(a, b, c))


@op(
    "pt_circumcenter",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The circumcentre of triangle abc: the centre of its circumscribed circle.",
)
def pt_circumcenter(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _point(*geom.circumcenter(a, b, c))


@op(
    "pt_incenter",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The incentre of triangle abc: the centre of its inscribed circle.",
)
def pt_incenter(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _point(*geom.incenter(a, b, c))


@op(
    "pt_excenter",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("which", "string")],
    returns="point",
    doc="The excentre of triangle abc opposite the vertex named by 'which' "
    "('A', 'B' or 'C').",
    defaults={"which": "A"},
)
def pt_excenter(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _point(*geom.excenter(a, b, c, str(args.get("which", "A")).upper()))


@op(
    "pt_orthocenter",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The orthocentre of triangle abc: the common point of its altitudes.",
)
def pt_orthocenter(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _point(*geom.orthocenter(a, b, c))


@op(
    "pt_nine_point_center",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The nine-point centre of triangle abc.",
)
def pt_nine_point_center(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _point(*geom.nine_point_center(a, b, c))


@op(
    "pt_division",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("ratio", "number"), ("internal", "boolean")],
    returns="point",
    doc="The point dividing ab in the given ratio. With internal=true the point "
    "lies between a and b; with internal=false it lies outside.",
    defaults={"internal": True},
)
def pt_division(f, args):
    a, b = _pt(args["a"].state), _pt(args["b"].state)
    ratio = float(args["ratio"])
    if ratio <= 0:
        raise DegenerateError("division ratio must be positive")
    if args.get("internal", True):
        point = geom.lerp(a, b, ratio / (1.0 + ratio))
    else:
        denom = ratio - 1.0
        if abs(denom) <= geom.EPS:
            raise DegenerateError("external division with ratio 1 is at infinity")
        point = geom.lerp(a, b, ratio / denom)
    return _point(*point)


@op(
    "pt_foot",
    family="pt",
    params=[("p", "ref"), ("line", "ref")],
    returns="point",
    doc="The foot of the perpendicular from a point to a line.",
)
def pt_foot(f, args):
    p = _pt(args["p"].state)
    line = args["line"].state
    return _point(*geom.project_point(p, line["a"], line["b"]))


@op(
    "pt_tangency",
    family="pt",
    params=[("p", "ref"), ("circle", "ref"), ("which", "number")],
    returns="point",
    doc="A tangency point of a tangent drawn from an external point to a "
    "circle. 'which' selects one of the two tangents (0 or 1).",
    defaults={"which": 0},
)
def pt_tangency(f, args):
    p = _pt(args["p"].state)
    circle = args["circle"].state
    return _point(*geom.tangent_point(p, circle, int(args.get("which", 0))))


@op(
    "pt_inverse",
    family="pt",
    params=[("p", "ref"), ("circle", "ref")],
    returns="point",
    doc="The inverse of a point with respect to a circle.",
)
def pt_inverse(f, args):
    p = _pt(args["p"].state)
    circle = args["circle"].state
    return _point(*geom.inverse_in_circle(p, circle))


@op(
    "pt_pole",
    family="pt",
    params=[("circle", "ref"), ("line", "ref")],
    returns="point",
    doc="The pole of a line with respect to a circle.",
)
def pt_pole(f, args):
    circle = args["circle"].state
    line = args["line"].state
    return _point(*geom.pole_of_line(circle, line["a"], line["b"]))


@op(
    "pt_harmonic_conjugate",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The harmonic conjugate of c with respect to a and b: the point d on "
    "line abc with cross ratio (a, b; c, d) = -1.",
)
def pt_harmonic_conjugate(f, args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    return _point(*geom.harmonic_conjugate(a, b, c))


@op(
    "pt_fermat",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("which", "number")],
    returns="point",
    doc="The Fermat (Torricelli) point of triangle abc: the point from which "
    "the three sides subtend 120 degrees. 'which' selects the first (1) or "
    "second (2) Fermat point.",
    defaults={"which": 1},
)
def pt_fermat(f, args):
    a, b, c = _triangle(args)
    return _point(*geom.fermat(a, b, c, int(args.get("which", 1))))


@op(
    "pt_random_on",
    family="pt",
    params=[("obj", "ref"), ("seed", "number")],
    returns="point",
    doc="A random point on a circle or a line. The same seed always gives the "
    "same point.",
    defaults={"seed": 0},
)
def pt_random_on(f, args):
    obj = args["obj"]
    rng = random.Random(int(args.get("seed", 0)))
    state = obj.state
    if "center" in state and "r" in state and "start" in state and "end" in state:
        return _point(*geom.arc_point(state, rng.uniform(0.0, 1.0)))
    if "center" in state and "r" in state:
        angle = rng.uniform(0.0, 360.0)
        return _point(*geom.point_at_angle(state["center"], state["r"], angle))
    if "a" in state and "b" in state:
        if obj.kind == "segment":
            lo, hi = 0.0, 1.0
        elif obj.kind == "ray":
            lo, hi = 0.0, 2.0
        else:
            lo, hi = -1.0, 2.0
        t = rng.uniform(lo, hi)
        return _point(*geom.lerp(state["a"], state["b"], t))
    raise DegenerateError(f"cannot pick a random point on a {obj.kind}")


# ---- further triangle centres -----------------------------------------


def _triangle(args):
    a, b, c = (_pt(args[k].state) for k in ("a", "b", "c"))
    geom.require_triangle(a, b, c)
    return a, b, c


@op(
    "pt_nagel",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The Nagel point of triangle abc: the point of concurrence of the "
    "lines joining each vertex to the touchpoint of the opposite excircle.",
)
def pt_nagel(f, args):
    a, b, c = _triangle(args)
    la, lb, lc = geom.sides(a, b, c)
    s = (la + lb + lc) / 2.0
    return _point(*geom.barycentric(a, b, c, (s - la, s - lb, s - lc)))


@op(
    "pt_gergonne",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The Gergonne point of triangle abc: the point of concurrence of the "
    "lines joining each vertex to the touchpoint of the opposite incircle.",
)
def pt_gergonne(f, args):
    a, b, c = _triangle(args)
    la, lb, lc = geom.sides(a, b, c)
    s = (la + lb + lc) / 2.0
    if min(s - la, s - lb, s - lc) <= geom.EPS:
        raise DegenerateError("degenerate triangle")
    return _point(
        *geom.barycentric(
            a, b, c, (1 / (s - la), 1 / (s - lb), 1 / (s - lc))
        )
    )


@op(
    "pt_spieker",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The Spieker centre of triangle abc: the incentre of its medial triangle.",
)
def pt_spieker(f, args):
    a, b, c = _triangle(args)
    la, lb, lc = geom.sides(a, b, c)
    return _point(*geom.barycentric(a, b, c, (lb + lc, lc + la, la + lb)))


@op(
    "pt_symmedian",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The symmedian (Lemoine) point of triangle abc: the point of "
    "concurrence of its three symmedians.",
)
def pt_symmedian(f, args):
    a, b, c = _triangle(args)
    la, lb, lc = geom.sides(a, b, c)
    return _point(*geom.barycentric(a, b, c, (la * la, lb * lb, lc * lc)))


@op(
    "pt_mittenpunkt",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref")],
    returns="point",
    doc="The Mittenpunkt of triangle abc: the point of concurrence of the "
    "lines joining each excentre to the midpoint of the opposite side.",
)
def pt_mittenpunkt(f, args):
    a, b, c = _triangle(args)
    la, lb, lc = geom.sides(a, b, c)
    return _point(
        *geom.barycentric(
            a,
            b,
            c,
            (la * (lb + lc - la), lb * (lc + la - lb), lc * (la + lb - lc)),
        )
    )


@op(
    "pt_isogonal_conjugate",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("p", "ref")],
    returns="point",
    doc="The isogonal conjugate of a point p in triangle abc: the point whose "
    "cevians are the reflections of ap, bp, cp in the angle bisectors.",
)
def pt_isogonal_conjugate(f, args):
    a, b, c = _triangle(args)
    p = _pt(args["p"].state)
    return _point(*geom.isogonal_conjugate(a, b, c, p))


def _angle_between(u, v):
    nu, nv = geom.norm(u), geom.norm(v)
    if nu <= geom.EPS or nv <= geom.EPS:
        raise DegenerateError("degenerate angle")
    cosang = max(-1.0, min(1.0, geom.dot(u, v) / (nu * nv)))
    return math.acos(cosang)


@op(
    "pt_similitude_center",
    family="pt",
    params=[("c1", "ref"), ("c2", "ref"), ("internal", "boolean")],
    returns="point",
    doc="The centre of similitude of two circles: the external centre by default "
    "(internal=false), or the internal centre with internal=true. Equal radii "
    "have no finite external centre.",
    defaults={"internal": False},
)
def pt_similitude_center(f, args):
    s1, s2 = args["c1"].state, args["c2"].state
    (x1, y1), (x2, y2) = s1["center"], s2["center"]
    r1, r2 = float(s1["r"]), float(s2["r"])
    if args.get("internal", False):
        denom = r1 + r2
        if abs(denom) <= geom.EPS:
            raise DegenerateError("two zero-radius circles have no similitude centre")
        return _point((r1 * x2 + r2 * x1) / denom, (r1 * y2 + r2 * y1) / denom)
    denom = r1 - r2
    if abs(denom) <= geom.EPS:
        raise DegenerateError(
            "equal radii have no finite external centre of similitude"
        )
    return _point((r1 * x2 - r2 * x1) / denom, (r1 * y2 - r2 * y1) / denom)


@op(
    "pt_brocard",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("which", "integer")],
    returns="point",
    doc="A Brocard point of triangle abc. which=1 (default) is the first "
    "Brocard point, where angle(OAB)=angle(OBC)=angle(OCA); which=2 is the "
    "second, where angle(OAC)=angle(OCB)=angle(OBA).",
    defaults={"which": 1},
)
def pt_brocard(f, args):
    a, b, c = _triangle(args)
    which = int(args.get("which", 1))
    if which not in (1, 2):
        raise ValueError("which must be 1 (first Brocard point) or 2 (second)")
    la, lb, lc = geom.sides(a, b, c)
    if which == 1:
        weights = (la * la * lc * lc, la * la * lb * lb, lb * lb * lc * lc)
    else:
        weights = (la * la * lb * lb, lb * lb * lc * lc, lc * lc * la * la)
    return _point(*geom.barycentric(a, b, c, weights))


@op(
    "pt_orthopole",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("p", "ref"), ("q", "ref")],
    returns="point",
    doc="The orthopole of the line through p and q with respect to triangle abc: "
    "drop perpendiculars from a, b, c to line pq and erect perpendiculars to "
    "bc, ca, ab through the feet; they concur at this point.",
)
def pt_orthopole(f, args):
    a, b, c = _triangle(args)
    p = _pt(args["p"].state)
    q = _pt(args["q"].state)
    return _point(*geom.orthopole(a, b, c, p, q))


@op(
    "pt_isodynamic",
    family="pt",
    params=[("a", "ref"), ("b", "ref"), ("c", "ref"), ("which", "integer")],
    returns="point",
    doc="An isodynamic point of triangle abc: the isogonal conjugate of the "
    "matching Fermat point. which=1 (default) is the first, which=2 the second.",
    defaults={"which": 1},
)
def pt_isodynamic(f, args):
    a, b, c = _triangle(args)
    which = int(args.get("which", 1))
    if which not in (1, 2):
        raise ValueError("which must be 1 (first isodynamic point) or 2 (second)")
    fermat_point = geom.fermat(a, b, c, which)
    return _point(*geom.isogonal_conjugate(a, b, c, fermat_point))


@op(
    "pt_radical_center",
    family="pt",
    params=[("c1", "ref"), ("c2", "ref"), ("c3", "ref")],
    returns="point",
    doc="The radical centre of three circles: the point where their pairwise "
    "radical axes meet, having equal power with respect to all three.",
)
def pt_radical_center(f, args):
    c1, c2, c3 = (args[key].state for key in ("c1", "c2", "c3"))
    return _point(*geom.radical_center(c1, c2, c3))
