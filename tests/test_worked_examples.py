"""End-to-end tests: the two problems this project was started for.

Both are built entirely from registered operations — no hard-coded coordinates
beyond the initial free points — and then checked by measuring the figure.
"""

import math

import pytest

from geometer_mcp.core import Figure

TOL = 1e-9

# the vertices of the regular pentagon, in degrees
PENTAGON_ANGLES = {"A": 90.0, "B": 162.0, "C": 234.0, "D": 306.0, "E": 18.0}


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def dist(f, a, b):
    p, q = xy(f, a), xy(f, b)
    return math.hypot(p[0] - q[0], p[1] - q[1])


def build_pentagon(radius=1.0):
    """A regular pentagon on a circle, plus its circumcircle."""
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    ids = {}
    for name, angle in PENTAGON_ANGLES.items():
        rad = math.radians(angle)
        p = f.call(
            "pt_free",
            {"x": radius * math.cos(rad), "y": radius * math.sin(rad)},
        )
        f.set_label(p.id, name)
        ids[name] = p.id
    circle = f.call("ci_center_point", {"center": centre.id, "through": ids["A"]})
    return f, ids, circle


def pentagon_side_lengths_equal(f, ids):
    sides = [
        dist(f, ids["A"], ids["B"]),
        dist(f, ids["B"], ids["C"]),
        dist(f, ids["C"], ids["D"]),
        dist(f, ids["D"], ids["E"]),
        dist(f, ids["E"], ids["A"]),
    ]
    return max(sides) - min(sides)


def test_pentagon_is_regular():
    f, ids, circle = build_pentagon()
    assert pentagon_side_lengths_equal(f, ids) < TOL
    # all vertices lie on the circumcircle
    for name in PENTAGON_ANGLES:
        p = xy(f, ids[name])
        assert math.hypot(p[0], p[1]) == pytest.approx(1.0, abs=1e-9)
    # the circumcircle has the right radius
    assert f.objs[circle.id].state["r"] == pytest.approx(1.0, abs=1e-9)


def test_pentagon_theorem_for_p_on_arc_bc():
    """PA + PD = PB + PC + PE for every P on the arc BC."""
    f, ids, circle = build_pentagon()
    # the arc BC runs counterclockwise from 162 to 234 degrees
    for angle in (162.0, 170.0, 180.0, 198.0, 210.0, 225.0, 234.0):
        p = f.call("pt_on_circle", {"circle": circle.id, "angle": angle})
        lhs = dist(f, p.id, ids["A"]) + dist(f, p.id, ids["D"])
        rhs = dist(f, p.id, ids["B"]) + dist(f, p.id, ids["C"]) + dist(f, p.id, ids["E"])
        assert lhs == pytest.approx(rhs, abs=1e-9), f"failed at {angle} degrees"


def test_pentagon_theorem_holds_for_a_scaled_pentagon():
    f, ids, circle = build_pentagon(radius=7.5)
    for angle in (170.0, 200.0, 230.0):
        p = f.call("pt_on_circle", {"circle": circle.id, "angle": angle})
        lhs = dist(f, p.id, ids["A"]) + dist(f, p.id, ids["D"])
        rhs = dist(f, p.id, ids["B"]) + dist(f, p.id, ids["C"]) + dist(f, p.id, ids["E"])
        assert lhs == pytest.approx(rhs, abs=1e-8)


def test_pentagon_theorem_fails_off_the_arc():
    """The relation is false for P outside arc BC: the arc restriction is
    essential, and a scratchpad must be able to show that."""
    f, ids, circle = build_pentagon()
    failures = 0
    for angle in (0.0, 45.0, 90.0, 306.0, 340.0):
        p = f.call("pt_on_circle", {"circle": circle.id, "angle": angle})
        lhs = dist(f, p.id, ids["A"]) + dist(f, p.id, ids["D"])
        rhs = dist(f, p.id, ids["B"]) + dist(f, p.id, ids["C"]) + dist(f, p.id, ids["E"])
        if abs(lhs - rhs) > 1e-9:
            failures += 1
    assert failures > 0


def test_pentagon_theorem_survives_drags():
    """Translate the whole figure: the relation must still hold."""
    f, ids, circle = build_pentagon()
    centre_id = f.objs[circle.id].deps[0]
    for dx, dy in ((0.0, 0.0), (2.0, 0.0), (-3.5, 1.25), (10.0, -7.0)):
        # move the centre and every vertex by the same offset: the pentagon
        # stays regular and the relation is translation invariant
        c = xy(f, centre_id)
        f.set_params(centre_id, {"x": c[0] + dx, "y": c[1] + dy})
        for name in PENTAGON_ANGLES:
            p = xy(f, ids[name])
            f.set_params(ids[name], {"x": p[0] + dx, "y": p[1] + dy})
        p = f.call("pt_on_circle", {"circle": circle.id, "angle": 198.0})
        lhs = dist(f, p.id, ids["A"]) + dist(f, p.id, ids["D"])
        rhs = dist(f, p.id, ids["B"]) + dist(f, p.id, ids["C"]) + dist(f, p.id, ids["E"])
        assert lhs == pytest.approx(rhs, abs=1e-8)


def test_pentagon_theorem_survives_scaling():
    """Scale the pentagon about its centre: the relation is scale invariant."""
    f, ids, circle = build_pentagon()
    centre_id = f.objs[circle.id].deps[0]
    for factor in (1.0, 2.5, 0.4):
        c = xy(f, centre_id)
        for name in PENTAGON_ANGLES:
            p = xy(f, ids[name])
            f.set_params(
                ids[name],
                {
                    "x": c[0] + factor * (p[0] - c[0]),
                    "y": c[1] + factor * (p[1] - c[1]),
                },
            )
        p = f.call("pt_on_circle", {"circle": circle.id, "angle": 198.0})
        lhs = dist(f, p.id, ids["A"]) + dist(f, p.id, ids["D"])
        rhs = dist(f, p.id, ids["B"]) + dist(f, p.id, ids["C"]) + dist(f, p.id, ids["E"])
        assert lhs == pytest.approx(rhs, abs=1e-8)


def test_pentagon_diagonals_all_equal():
    f, ids, _ = build_pentagon()
    diagonals = [
        dist(f, ids["A"], ids["C"]),
        dist(f, ids["B"], ids["D"]),
        dist(f, ids["C"], ids["E"]),
        dist(f, ids["D"], ids["A"]),
        dist(f, ids["E"], ids["B"]),
    ]
    assert max(diagonals) - min(diagonals) < TOL
    # and the diagonal-to-side ratio is the golden ratio
    side = dist(f, ids["A"], ids["B"])
    ratio = diagonals[0] / side
    assert ratio == pytest.approx((1 + math.sqrt(5)) / 2, rel=1e-9)


# ---- the 10-14-12 triangle ---------------------------------------------


def build_triangle_10_14_12():
    """B = (0,0), C = (12,0), A = (2, 4*sqrt(6)) — sides 10, 14, 12."""
    f = Figure()
    b = f.call("pt_free", {"x": 0.0, "y": 0.0})
    c = f.call("pt_free", {"x": 12.0, "y": 0.0})
    a = f.call("pt_free", {"x": 2.0, "y": 4 * math.sqrt(6)})
    f.set_label(b.id, "B")
    f.set_label(c.id, "C")
    f.set_label(a.id, "A")

    # the internal bisector from A, and its foot E on BC
    bisector = f.call("ln_angle_bisector", {"vertex": a.id, "a": b.id, "c": c.id})
    bc = f.call("ln_two_points", {"a": b.id, "b": c.id})
    e = f.call("ix_line_line", {"l1": bisector.id, "l2": bc.id})
    f.set_label(e.id, "E")

    m = f.call("pt_midpoint", {"a": b.id, "b": c.id})
    f.set_label(m.id, "M")

    # the perpendicular from B to the bisector, and S = BD n AM
    d = f.call("pt_foot", {"p": b.id, "line": bisector.id})
    f.set_label(d.id, "D")
    bd = f.call("ln_two_points", {"a": b.id, "b": d.id})
    am = f.call("ln_two_points", {"a": a.id, "b": m.id})
    s = f.call("ix_line_line", {"l1": bd.id, "l2": am.id})
    f.set_label(s.id, "F")  # the statement calls S, F in triangle MFE
    return f, {"A": a.id, "B": b.id, "C": c.id, "E": e.id, "M": m.id, "D": d.id, "F": s.id}


def test_triangle_has_the_stated_side_lengths():
    f, ids = build_triangle_10_14_12()
    assert dist(f, ids["A"], ids["B"]) == pytest.approx(10.0, abs=1e-9)
    assert dist(f, ids["A"], ids["C"]) == pytest.approx(14.0, abs=1e-9)
    assert dist(f, ids["B"], ids["C"]) == pytest.approx(12.0, abs=1e-9)


def test_bisector_meets_bc_in_the_ratio_10_to_14():
    f, ids = build_triangle_10_14_12()
    e = xy(f, ids["E"])
    be = e[0] - xy(f, ids["B"])[0]
    ec = xy(f, ids["C"])[0] - e[0]
    assert be == pytest.approx(5.0, abs=1e-9)
    assert ec == pytest.approx(7.0, abs=1e-9)
    assert be / ec == pytest.approx(10 / 14, rel=1e-12)


def test_d_is_the_foot_of_the_perpendicular_from_b():
    f, ids = build_triangle_10_14_12()
    d = xy(f, ids["D"])
    b = xy(f, ids["B"])
    a = xy(f, ids["A"])
    e = xy(f, ids["E"])
    # BD is perpendicular to AE
    assert (d[0] - b[0]) * (e[0] - a[0]) + (d[1] - b[1]) * (e[1] - a[1]) == pytest.approx(
        0.0, abs=1e-9
    )
    # and D lies on AE
    cross = (e[0] - a[0]) * (d[1] - a[1]) - (e[1] - a[1]) * (d[0] - a[0])
    assert cross == pytest.approx(0.0, abs=1e-9)


def test_triangles_mfe_and_mab_are_similar():
    """The stated similarity: MFE ~ MAB with ratio 1/6."""
    f, ids = build_triangle_10_14_12()
    # ME / MB = 1/6
    me = dist(f, ids["M"], ids["E"])
    mb = dist(f, ids["M"], ids["B"])
    assert me == pytest.approx(mb / 6, abs=1e-9)

    # MS / MA = 1/6
    ms = dist(f, ids["M"], ids["F"])
    ma = dist(f, ids["M"], ids["A"])
    assert ms == pytest.approx(ma / 6, abs=1e-9)

    # and the included angle at M is shared, since M, E, B and M, F, A are collinear
    e = xy(f, ids["E"])
    m = xy(f, ids["M"])
    b = xy(f, ids["B"])
    fpt = xy(f, ids["F"])
    a = xy(f, ids["A"])
    # E and B are on the same ray from M, F and A on the same ray from M
    assert (e[0] - m[0]) * (b[0] - m[0]) + (e[1] - m[1]) * (b[1] - m[1]) > 0
    assert (fpt[0] - m[0]) * (a[0] - m[0]) + (fpt[1] - m[1]) * (a[1] - m[1]) > 0

    # so by SAS the triangles are similar with ratio 1/6
    assert dist(f, ids["E"], ids["F"]) == pytest.approx(dist(f, ids["B"], ids["A"]) / 6, abs=1e-9)


def test_ef_is_five_thirds():
    f, ids = build_triangle_10_14_12()
    assert dist(f, ids["E"], ids["F"]) == pytest.approx(5 / 3, abs=1e-9)


def test_ef_follows_from_the_similarity_ratio():
    """EF = AB/6 = 10/6 = 5/3, so the two statements agree."""
    f, ids = build_triangle_10_14_12()
    ratio = dist(f, ids["M"], ids["E"]) / dist(f, ids["M"], ids["B"])
    assert dist(f, ids["E"], ids["F"]) == pytest.approx(
        ratio * dist(f, ids["A"], ids["B"]), abs=1e-9
    )


def test_the_construction_is_reproducible_from_json():
    f, _ids = build_triangle_10_14_12()
    g = Figure.from_json(f.to_json())
    assert g.list_objects() == f.list_objects()
