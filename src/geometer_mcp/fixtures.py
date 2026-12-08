"""The two worked examples from the spec, as reusable builders.

- ``build_pentagon`` — a regular pentagon with P restricted to arc BC, where
  ``dist(P,A) + dist(P,D) == dist(P,B) + dist(P,C) + dist(P,E)``.
- ``build_triangle_10_14_12`` — the rigid 10-14-12 configuration in which
  triangles MSE and MAB are similar and ``ES = 5/3``.
"""

from __future__ import annotations

import math

from .core import Figure

PENTAGON_ANGLES = {
    "A": 90.0,
    "B": 162.0,
    "C": 234.0,
    "D": 306.0,
    "E": 18.0,
}


def build_pentagon(radius: float = 1.0) -> Figure:
    """A regular pentagon on a circle of the given radius.

    Every vertex angle is pinned with a zero-width range, so a drag-test only
    moves the centre, the radius-defining point, and P. P's range is the open
    arc BC, where the relation holds.
    """
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    f.set_label(centre.id, "O")
    vertex = f.call("pt_free", {"x": float(radius), "y": 0.0})
    f.set_label(vertex.id, "V")
    circle = f.call("ci_center_point", {"center": centre, "through": vertex})

    for name, angle in PENTAGON_ANGLES.items():
        p = f.call(
            "pt_on_circle",
            {"circle": circle, "angle": angle, "range": [angle, angle]},
        )
        f.set_label(p.id, name)

    b = PENTAGON_ANGLES["B"]
    c = PENTAGON_ANGLES["C"]
    p = f.call(
        "pt_on_circle",
        {
            "circle": circle,
            "angle": (b + c) / 2.0,
            "range": [b + 0.5, c - 0.5],
        },
    )
    f.set_label(p.id, "P")
    return f


def build_triangle_10_14_12() -> Figure:
    """B=(0,0), C=(12,0), A=(2,4*sqrt(6)); E the internal bisector foot,
    M the midpoint of BC, D the foot from B to AE, S = BD x AM."""
    f = Figure()
    a = f.call("pt_free", {"x": 2.0, "y": 4.0 * math.sqrt(6.0)})
    b = f.call("pt_free", {"x": 0.0, "y": 0.0})
    c = f.call("pt_free", {"x": 12.0, "y": 0.0})
    f.set_label(a.id, "A")
    f.set_label(b.id, "B")
    f.set_label(c.id, "C")

    # angle-bisector theorem: BE:EC = AB:AC = 10:14 = 5:7
    e = f.call("pt_division", {"a": b, "b": c, "ratio": 5.0 / 7.0})
    f.set_label(e.id, "E")
    m = f.call("pt_midpoint", {"a": b, "b": c})
    f.set_label(m.id, "M")

    line_ae = f.call("ln_two_points", {"a": a, "b": e})
    perpendicular = f.call("ln_perpendicular", {"through": b, "line": line_ae})
    d = f.call("ix_line_line", {"l1": perpendicular, "l2": line_ae})
    f.set_label(d.id, "D")

    line_am = f.call("ln_two_points", {"a": a, "b": m})
    s = f.call("ix_line_line", {"l1": perpendicular, "l2": line_am})
    f.set_label(s.id, "S")
    return f
