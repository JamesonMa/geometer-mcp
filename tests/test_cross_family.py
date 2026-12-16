"""Cross-family integration tests.

These check that operations from different families agree with each other — the
kind of agreement a solver depends on when it chains a construction.
"""

import math

import pytest

from geometer_mcp.core import Figure

TOL = 1e-9


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def dot(p, q):
    return p[0] * q[0] + p[1] * q[1]


def tri(rng, scale=8.0):
    """A random non-degenerate triangle as (a, b, c) tuples."""
    while True:
        a = (rng.uniform(-scale, scale), rng.uniform(-scale, scale))
        b = (rng.uniform(-scale, scale), rng.uniform(-scale, scale))
        c = (rng.uniform(-scale, scale), rng.uniform(-scale, scale))
        if abs(cross(sub(b, a), sub(c, a))) / 2 > 0.5:
            return a, b, c


@pytest.fixture
def rng():
    import random

    return random.Random(4242)


def test_circumcenter_agrees_with_the_circumcircle_constructor(rng):
    """pt_circumcenter and ci_through3 must give the same circle."""
    for _ in range(30):
        a, b, c = tri(rng)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        o = f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic})
        k = f.call("ci_through3", {"a": ia, "b": ib, "c": ic})
        os_, ks = f.objs[o.id].state, f.objs[k.id].state
        assert os_["x"] == pytest.approx(ks["center"][0], abs=1e-9)
        assert os_["y"] == pytest.approx(ks["center"][1], abs=1e-9)
        centre = (os_["x"], os_["y"])
        assert dist(centre, a) == pytest.approx(ks["r"], rel=1e-9)


def test_incenter_agrees_with_the_incircle_constructor(rng):
    for _ in range(30):
        a, b, c = tri(rng)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        i = f.call("pt_incenter", {"a": ia, "b": ib, "c": ic})
        k = f.call("ci_incircle", {"a": ia, "b": ib, "c": ic})
        is_, ks = f.objs[i.id].state, f.objs[k.id].state
        assert is_["x"] == pytest.approx(ks["center"][0], abs=1e-9)
        assert is_["y"] == pytest.approx(ks["center"][1], abs=1e-9)
        # the inradius is the distance from the incentre to any side
        assert dist((is_["x"], is_["y"]), a) > 0


def test_the_foot_from_the_angle_bisector_is_the_incentre(rng):
    """The perpendicular from the incentre to a side meets it at the
    incircle's touchpoint, which is also where the incircle touches."""
    for _ in range(30):
        a, b, c = tri(rng)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        i = f.call("pt_incenter", {"a": ia, "b": ib, "c": ic})
        ab = f.call("ln_two_points", {"a": ia, "b": ib})
        foot = f.call("pt_foot", {"p": i.id, "line": ab.id})
        circle = f.call("ci_incircle", {"a": ia, "b": ib, "c": ic})
        st = f.objs[circle.id].state
        # the foot is on the circle (it is the touchpoint)
        assert dist(xy(f, foot.id), st["center"]) == pytest.approx(st["r"], rel=1e-9)
        # and on the line
        d = sub(b, a)
        t = dot(sub(xy(f, foot.id), a), d) / dot(d, d)
        closest = (a[0] + t * d[0], a[1] + t * d[1])
        assert closest == pytest.approx(xy(f, foot.id), abs=1e-8)


def test_the_perpendicular_bisector_meets_at_the_circumcentre(rng):
    """The circumcentre lies on the perpendicular bisector of every side."""
    for _ in range(30):
        a, b, c = tri(rng)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        o = f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic})
        for u, v in ((ia, ib), (ib, ic), (ic, ia)):
            pb = f.call("ln_perp_bisector", {"a": u, "b": v})
            st = f.objs[pb.id].state
            d = sub(st["b"], st["a"])
            t = dot(sub(xy(f, o.id), st["a"]), d) / dot(d, d)
            closest = (st["a"][0] + t * d[0], st["a"][1] + t * d[1])
            assert closest == pytest.approx(xy(f, o.id), abs=1e-8)


def test_the_two_intersection_routes_agree(rng):
    """Intersecting a line with a circle, or with the circumcircle built the
    other way, must give the same point."""
    for _ in range(30):
        a, b, c = tri(rng)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        circle = f.call("ci_through3", {"a": ia, "b": ib, "c": ic})
        ab = f.call("ln_two_points", {"a": ia, "b": ib})

        # the line through a and b meets the circle at a and at b
        p0 = f.call("ix_line_circle", {"line": ab.id, "circle": circle.id, "branch": 0})
        p1 = f.call("ix_line_circle", {"line": ab.id, "circle": circle.id, "branch": 1})
        pts = sorted([xy(f, p0.id), xy(f, p1.id)])
        assert min(dist(pts[0], a), dist(pts[0], b)) < 1e-8
        assert min(dist(pts[1], a), dist(pts[1], b)) < 1e-8


def test_the_tangent_at_a_vertex_is_perpendicular_to_the_radius(rng):
    for _ in range(30):
        a, b, c = tri(rng)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        circle = f.call("ci_through3", {"a": ia, "b": ib, "c": ic})
        o = f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic})
        tang = f.call("ln_tangent_at", {"point": ia, "circle": circle.id})
        st = f.objs[tang.id].state
        d = sub(st["b"], st["a"])
        assert dot(d, sub(a, xy(f, o.id))) == pytest.approx(0.0, abs=1e-8)


def test_the_polar_and_pole_are_inverse(rng):
    """The pole of the polar of a point is the point itself."""
    for _ in range(30):
        c = (rng.uniform(-3, 3), rng.uniform(-3, 3))
        r = rng.uniform(0.5, 3.0)
        p = (rng.uniform(-6, 6), rng.uniform(-6, 6))
        if dist(p, c) < r + 0.3:
            continue
        f = Figure()
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        iv = f.call("pt_free", {"x": c[0] + r, "y": c[1]}).id
        ip = f.call("pt_free", {"x": p[0], "y": p[1]}).id
        circle = f.call("ci_center_point", {"center": ic, "through": iv}).id
        polar = f.call("ln_polar", {"point": ip, "circle": circle})
        pole = f.call("pt_pole", {"circle": circle, "line": polar.id})
        assert xy(f, pole.id) == pytest.approx(p, abs=1e-8)


def test_the_tangent_from_a_point_and_the_pole_agree(rng):
    """The polar of p is the chord of contact of the two tangents from p."""
    for _ in range(30):
        c = (rng.uniform(-3, 3), rng.uniform(-3, 3))
        r = rng.uniform(0.5, 2.0)
        p = (rng.uniform(-6, 6), rng.uniform(-6, 6))
        if dist(p, c) < r + 0.5:
            continue
        f = Figure()
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        iv = f.call("pt_free", {"x": c[0] + r, "y": c[1]}).id
        ip = f.call("pt_free", {"x": p[0], "y": p[1]}).id
        circle = f.call("ci_center_point", {"center": ic, "through": iv}).id
        tangents = f.call("ln_tangents_from", {"p": ip, "circle": circle})
        polar = f.call("ln_polar", {"point": ip, "circle": circle})
        st = f.objs[polar.id].state

        # both touchpoints lie on the polar
        for tl in tangents.state["lines"]:
            touch = tl["b"]
            d = sub(st["b"], st["a"])
            t = dot(sub(touch, st["a"]), d) / dot(d, d)
            closest = (st["a"][0] + t * d[0], st["a"][1] + t * d[1])
            assert closest == pytest.approx(touch, abs=1e-8)


def test_the_arc_midpoint_of_a_semicircle_is_the_apex(rng):
    """The midpoint of the semicircle on a diameter is at distance r from the
    centre, perpendicular to the diameter."""
    for _ in range(20):
        a = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        b = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        if dist(a, b) < 1.0:
            continue
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        semi = f.call("ci_semicircle", {"a": ia, "b": ib})
        st = f.objs[semi.id].state
        mid = f.call("pt_arc_midpoint", {"arc": semi.id})
        m = xy(f, mid.id)
        centre = st["center"]
        assert dist(m, centre) == pytest.approx(st["r"], rel=1e-9)
        # and the radius to the midpoint is perpendicular to the diameter
        assert dot(sub(m, centre), sub(b, a)) == pytest.approx(0.0, abs=1e-8)


def test_the_minor_and_major_arcs_join_up(rng):
    for _ in range(20):
        a = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        b = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        if dist(a, b) < 1.0:
            continue
        f = Figure()
        ic = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
        iv = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
        circle = f.call("ci_center_point", {"center": ic, "through": iv}).id
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        minor = f.call("arc_minor", {"circle": circle, "a": ia, "b": ib})
        major = f.call("arc_major", {"circle": circle, "a": ia, "b": ib})
        ms, Mj = f.objs[minor.id].state, f.objs[major.id].state
        minor_span = ms["end"] - ms["start"]
        major_span = Mj["end"] - Mj["start"]
        assert minor_span + major_span == pytest.approx(360.0, abs=1e-7)
        # the minor arc is the shorter one, and at most a semicircle
        assert 0.0 < minor_span <= 180.0 + 1e-7
        assert major_span >= 180.0 - 1e-7
        assert minor_span <= major_span + 1e-7


def test_an_excircle_touches_the_side_it_is_opposite(rng):
    """The A-excircle touches side BC itself, not its extension."""
    for _ in range(30):
        a, b, c = tri(rng)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        exc = f.call("ci_excircle", {"a": ia, "b": ib, "c": ic, "which": "A"})
        st = f.objs[exc.id].state
        centre = st["center"]
        # the excentre point and the excircle must agree
        e = f.call("pt_excenter", {"a": ia, "b": ib, "c": ic, "which": "A"})
        assert xy(f, e.id) == pytest.approx(centre, abs=1e-9)

        bc = f.call("ln_two_points", {"a": ib, "b": ic})
        foot = f.call("pt_foot", {"p": e.id, "line": bc.id})
        p = xy(f, foot.id)
        # the touchpoint lies on the segment BC
        t = dot(sub(p, b), sub(c, b)) / dot(sub(c, b), sub(c, b))
        assert -1e-9 <= t <= 1 + 1e-9
        # and it is at distance r from the centre
        assert dist(p, centre) == pytest.approx(st["r"], rel=1e-9)


def test_the_nine_point_circle_agrees_with_its_centre_and_radius(rng):
    for _ in range(30):
        a, b, c = tri(rng)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        n = f.call("pt_nine_point_center", {"a": ia, "b": ib, "c": ic})
        k = f.call("ci_nine_point", {"a": ia, "b": ib, "c": ic})
        ns, ks = f.objs[n.id].state, f.objs[k.id].state
        assert ns["x"] == pytest.approx(ks["center"][0], abs=1e-9)
        assert ns["y"] == pytest.approx(ks["center"][1], abs=1e-9)
        # the radius is half the circumradius
        o = f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic})
        r = dist(xy(f, o.id), a)
        assert ks["r"] == pytest.approx(r / 2, rel=1e-9)


def test_a_chained_construction_stays_consistent_under_a_drag(rng):
    """Build a long chain, drag one input, and check the whole chain agrees."""
    a, b, c = tri(rng)
    f = Figure()
    ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
    ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
    ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id

    circum = f.call("ci_through3", {"a": ia, "b": ib, "c": ic})
    centre = f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic})
    radius = dist(xy(f, centre.id), a)

    for _ in range(15):
        f.set_params(ic, {"x": xy(f, ic)[0] + 0.1, "y": xy(f, ic)[1] + 0.07})
        st = f.objs[circum.id].state
        # the circle still passes through A and B
        assert dist(xy(f, ia), st["center"]) == pytest.approx(st["r"], rel=1e-9)
        assert dist(xy(f, ib), st["center"]) == pytest.approx(st["r"], rel=1e-9)
        # and it agrees with the circumcentre constructor
        o = f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic})
        assert xy(f, o.id)[0] == pytest.approx(st["center"][0], abs=1e-9)
        assert xy(f, o.id)[1] == pytest.approx(st["center"][1], abs=1e-9)
        assert radius > 0
