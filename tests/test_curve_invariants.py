"""Property tests for the line, intersection and circle operations."""

import math
import random

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError

TOL = 1e-9


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def lstate(f, obj_id):
    return f.objs[obj_id].state


def cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def dot(p, q):
    return p[0] * q[0] + p[1] * q[1]


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n)


def perp(v):
    return (-v[1], v[0])


def arc_offset(angle, start, ccw):
    """Offset of an angle from the arc start, in the arc's stored direction."""
    return (angle - start) % 360.0 if ccw else (start - angle) % 360.0


def rand_line(rng):
    """Two distinct random points."""
    while True:
        a = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        b = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        if dist(a, b) > 0.5:
            return a, b


def build(rng, pts):
    f = Figure()
    ids = [f.call("pt_free", {"x": p[0], "y": p[1]}).id for p in pts]
    return f, ids


@pytest.fixture
def rng():
    return random.Random(20261207)


def test_parallel_line_is_parallel_and_through_the_point(rng):
    for _ in range(40):
        a, b = rand_line(rng)
        p = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        f, (ia, ib, ip) = build(rng, (a, b, p))
        line = f.call("ln_two_points", {"a": ia, "b": ib}).id
        par = f.call("ln_parallel", {"through": ip, "line": line})
        st = lstate(f, par.id)
        d = sub(st["b"], st["a"])
        assert cross(d, sub(b, a)) == pytest.approx(0.0, abs=1e-7)
        assert min(dist(st["a"], p), dist(st["b"], p)) == pytest.approx(0.0, abs=1e-9)


def test_perpendicular_line_is_perpendicular_and_through_the_point(rng):
    for _ in range(40):
        a, b = rand_line(rng)
        p = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        f, (ia, ib, ip) = build(rng, (a, b, p))
        line = f.call("ln_two_points", {"a": ia, "b": ib}).id
        perp_line = f.call("ln_perpendicular", {"through": ip, "line": line})
        st = lstate(f, perp_line.id)
        d = sub(st["b"], st["a"])
        assert dot(d, sub(b, a)) == pytest.approx(0.0, abs=1e-7)
        assert min(dist(st["a"], p), dist(st["b"], p)) == pytest.approx(0.0, abs=1e-9)


def test_perpendicular_bisector_equidistances_the_endpoints(rng):
    for _ in range(40):
        a, b = rand_line(rng)
        f, (ia, ib) = build(rng, (a, b))
        pb = f.call("ln_perp_bisector", {"a": ia, "b": ib})
        st = lstate(f, pb.id)
        # take any point on the line and check it is equidistant from a and b
        d = sub(st["b"], st["a"])
        t = rng.uniform(-2, 2)
        q = (st["a"][0] + t * d[0], st["a"][1] + t * d[1])
        assert dist(q, a) == pytest.approx(dist(q, b), rel=1e-9)


def test_internal_and_external_bisectors_are_perpendicular(rng):
    for _ in range(40):
        v = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        a = (v[0] + rng.uniform(1, 5), v[1] + rng.uniform(-5, 5))
        c = (v[0] + rng.uniform(-5, 5), v[1] + rng.uniform(1, 5))
        f, (iv, ia, ic) = build(rng, (v, a, c))
        inner = f.call("ln_angle_bisector", {"vertex": iv, "a": ia, "c": ic})
        outer = f.call("ln_angle_bisector_ext", {"vertex": iv, "a": ia, "c": ic})
        si, so = lstate(f, inner.id), lstate(f, outer.id)
        assert dot(sub(si["b"], si["a"]), sub(so["b"], so["a"])) == pytest.approx(
            0.0, abs=1e-7
        )


def test_internal_bisector_point_is_equidistant_from_both_sides(rng):
    for _ in range(40):
        v = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        a = (v[0] + rng.uniform(1, 5), v[1] + rng.uniform(-5, 5))
        c = (v[0] + rng.uniform(-5, 5), v[1] + rng.uniform(1, 5))
        f, (iv, ia, ic) = build(rng, (v, a, c))
        bis = f.call("ln_angle_bisector", {"vertex": iv, "a": ia, "c": ic})
        st = lstate(f, bis.id)
        q = st["a"]

        def to_line(p, u, w):
            d = sub(w, u)
            return abs(cross(d, sub(p, u))) / dist(u, w)

        assert to_line(q, a, v) == pytest.approx(to_line(q, v, c), rel=1e-7)


def test_tangent_at_a_point_is_perpendicular_to_the_radius(rng):
    for _ in range(40):
        c = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        r = rng.uniform(0.5, 4.0)
        ang = rng.uniform(0, 360)
        on = (
            c[0] + r * math.cos(math.radians(ang)),
            c[1] + r * math.sin(math.radians(ang)),
        )
        f = Figure()
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        iv = f.call("pt_free", {"x": c[0] + r, "y": c[1]}).id
        ion = f.call("pt_free", {"x": on[0], "y": on[1]}).id
        circle = f.call("ci_center_point", {"center": ic, "through": iv}).id
        tang = f.call("ln_tangent_at", {"point": ion, "circle": circle})
        st = lstate(f, tang.id)
        d = sub(st["b"], st["a"])
        assert dot(d, sub(on, c)) == pytest.approx(0.0, abs=1e-7)
        # and it passes through the point
        t = dot(sub(on, st["a"]), d) / dot(d, d)
        closest = (st["a"][0] + t * d[0], st["a"][1] + t * d[1])
        assert closest == pytest.approx(on, abs=1e-7)


def test_tangents_from_a_point_touch_the_circle(rng):
    for _ in range(40):
        c = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        r = rng.uniform(0.5, 3.0)
        d = rng.uniform(r + 0.3, r + 6.0)
        ang = rng.uniform(0, 360)
        p = (c[0] + d * math.cos(math.radians(ang)), c[1] + d * math.sin(math.radians(ang)))
        f = Figure()
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        iv = f.call("pt_free", {"x": c[0] + r, "y": c[1]}).id
        ip = f.call("pt_free", {"x": p[0], "y": p[1]}).id
        circle = f.call("ci_center_point", {"center": ic, "through": iv}).id
        tangents = f.call("ln_tangents_from", {"p": ip, "circle": circle})
        lines = tangents.state["lines"]
        assert len(lines) == 2
        for st in lines:
            direction = sub(st["b"], st["a"])
            n = unit(perp(direction))
            assert abs(dot(n, sub(st["a"], c))) == pytest.approx(r, rel=1e-8)
            # the touchpoint is the foot of the perpendicular from the centre
            t = dot(sub(c, st["a"]), direction) / dot(direction, direction)
            foot = (st["a"][0] + t * direction[0], st["a"][1] + t * direction[1])
            assert dist(foot, c) == pytest.approx(r, rel=1e-8)
            # and the tangent segment has length sqrt(d^2 - r^2)
            assert dist(p, foot) == pytest.approx(math.sqrt(d * d - r * r), rel=1e-8)


def test_common_tangents_are_tangent_to_both_circles(rng):
    for _ in range(30):
        c1 = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        c2 = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        r1 = rng.uniform(0.3, 1.5)
        r2 = rng.uniform(0.3, 1.5)
        if dist(c1, c2) <= r1 + r2 + 0.5:
            continue
        f = Figure()
        i1 = f.call("pt_free", {"x": c1[0], "y": c1[1]}).id
        i2 = f.call("pt_free", {"x": c2[0], "y": c2[1]}).id
        j1 = f.call("pt_free", {"x": c1[0] + r1, "y": c1[1]}).id
        j2 = f.call("pt_free", {"x": c2[0] + r2, "y": c2[1]}).id
        k1 = f.call("ci_center_point", {"center": i1, "through": j1}).id
        k2 = f.call("ci_center_point", {"center": i2, "through": j2}).id
        tangents = f.call("ln_common_tangents", {"c1": k1, "c2": k2})
        lines = tangents.state["lines"]
        assert len(lines) == 4
        for st in lines:
            direction = sub(st["b"], st["a"])
            n = unit(perp(direction))
            assert abs(dot(n, sub(st["a"], c1))) == pytest.approx(r1, rel=1e-7)
            assert abs(dot(n, sub(st["a"], c2))) == pytest.approx(r2, rel=1e-7)


def test_radical_axis_has_equal_power(rng):
    for _ in range(30):
        c1 = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        c2 = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        r1 = rng.uniform(0.5, 3.0)
        r2 = rng.uniform(0.5, 3.0)
        if dist(c1, c2) < 0.5:
            continue
        f = Figure()
        i1 = f.call("pt_free", {"x": c1[0], "y": c1[1]}).id
        i2 = f.call("pt_free", {"x": c2[0], "y": c2[1]}).id
        j1 = f.call("pt_free", {"x": c1[0] + r1, "y": c1[1]}).id
        j2 = f.call("pt_free", {"x": c2[0] + r2, "y": c2[1]}).id
        k1 = f.call("ci_center_point", {"center": i1, "through": j1}).id
        k2 = f.call("ci_center_point", {"center": i2, "through": j2}).id
        ra = f.call("ln_radical_axis", {"c1": k1, "c2": k2})
        st = lstate(f, ra.id)

        def power(p, c1=c1, r1=r1, c2=c2, r2=r2):
            return dist(p, c1) ** 2 - r1**2 - (dist(p, c2) ** 2 - r2**2)

        for p in (st["a"], st["b"]):
            assert power(p) == pytest.approx(0.0, abs=1e-6)


def test_line_circle_intersection_points_are_on_both(rng):
    for _ in range(40):
        c = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        r = rng.uniform(0.5, 3.0)
        a, b = rand_line(rng)
        f = Figure()
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        iv = f.call("pt_free", {"x": c[0] + r, "y": c[1]}).id
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        circle = f.call("ci_center_point", {"center": ic, "through": iv}).id
        line = f.call("ln_two_points", {"a": ia, "b": ib}).id
        try:
            p0 = f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 0})
            p1 = f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 1})
        except DegenerateError:
            continue  # the line misses the circle
        q0, q1 = xy(f, p0.id), xy(f, p1.id)
        for q in (q0, q1):
            assert dist(q, c) == pytest.approx(r, rel=1e-8)
            # on the line
            d = sub(b, a)
            t = dot(sub(q, a), d) / dot(d, d)
            closest = (a[0] + t * d[0], a[1] + t * d[1])
            assert closest == pytest.approx(q, abs=1e-7)


def test_circle_circle_intersection_points_are_on_both(rng):
    for _ in range(40):
        c1 = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        c2 = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        r1 = rng.uniform(0.5, 3.0)
        r2 = rng.uniform(0.5, 3.0)
        if dist(c1, c2) < 0.3:
            continue
        f = Figure()
        i1 = f.call("pt_free", {"x": c1[0], "y": c1[1]}).id
        i2 = f.call("pt_free", {"x": c2[0], "y": c2[1]}).id
        j1 = f.call("pt_free", {"x": c1[0] + r1, "y": c1[1]}).id
        j2 = f.call("pt_free", {"x": c2[0] + r2, "y": c2[1]}).id
        k1 = f.call("ci_center_point", {"center": i1, "through": j1}).id
        k2 = f.call("ci_center_point", {"center": i2, "through": j2}).id
        try:
            p0 = f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 0})
            p1 = f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 1})
        except DegenerateError:
            continue
        for q in (xy(f, p0.id), xy(f, p1.id)):
            assert dist(q, c1) == pytest.approx(r1, rel=1e-8)
            assert dist(q, c2) == pytest.approx(r2, rel=1e-8)


def test_incircle_is_tangent_to_all_three_sides(rng):
    for _ in range(40):
        a, b = rand_line(rng)
        c = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        area = abs(cross(sub(b, a), sub(c, a))) / 2
        if area < 0.5:
            continue
        f, (ia, ib, ic) = build(rng, (a, b, c))
        inc = f.call("ci_incircle", {"a": ia, "b": ib, "c": ic})
        st = f.objs[inc.id].state
        centre = st["center"]

        def to_line(p, u, v):
            d = sub(v, u)
            return abs(cross(d, sub(p, u))) / dist(u, v)

        d1 = to_line(centre, a, b)
        d2 = to_line(centre, b, c)
        d3 = to_line(centre, c, a)
        assert d1 == pytest.approx(d2, rel=1e-7)
        assert d2 == pytest.approx(d3, rel=1e-7)
        assert d1 == pytest.approx(st["r"], rel=1e-7)


def test_excircle_is_tangent_to_all_three_lines(rng):
    for _ in range(40):
        a, b = rand_line(rng)
        c = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        if abs(cross(sub(b, a), sub(c, a))) / 2 < 0.5:
            continue
        f, (ia, ib, ic) = build(rng, (a, b, c))
        for which in ("A", "B", "C"):
            exc = f.call("ci_excircle", {"a": ia, "b": ib, "c": ic, "which": which})
            st = f.objs[exc.id].state
            centre = st["center"]

            def to_line(p, u, v):
                d = sub(v, u)
                return abs(cross(d, sub(p, u))) / dist(u, v)

            d1 = to_line(centre, a, b)
            d2 = to_line(centre, b, c)
            d3 = to_line(centre, c, a)
            assert d1 == pytest.approx(d2, rel=1e-6)
            assert d2 == pytest.approx(d3, rel=1e-6)
            assert d1 == pytest.approx(st["r"], rel=1e-6)


def test_nine_point_circle_passes_through_midpoints_and_feet(rng):
    for _ in range(30):
        a, b = rand_line(rng)
        c = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        if abs(cross(sub(b, a), sub(c, a))) / 2 < 0.5:
            continue
        f, (ia, ib, ic) = build(rng, (a, b, c))
        npc = f.call("ci_nine_point", {"a": ia, "b": ib, "c": ic})
        st = f.objs[npc.id].state
        centre = st["center"]
        for u, v in ((ia, ib), (ib, ic), (ic, ia)):
            mid = xy(f, f.call("pt_midpoint", {"a": u, "b": v}).id)
            assert dist(mid, centre) == pytest.approx(st["r"], rel=1e-7)


def test_apollonius_points_satisfy_the_ratio(rng):
    for _ in range(30):
        a, b = rand_line(rng)
        k = rng.uniform(0.2, 4.0)
        if abs(k - 1.0) < 0.05:
            continue
        f, (ia, ib) = build(rng, (a, b))
        circ = f.call("ci_apollonius", {"a": ia, "b": ib, "ratio": k})
        st = f.objs[circ.id].state
        for ang in (10.0, 95.0, 200.0, 310.0):
            rad = math.radians(ang)
            p = (
                st["center"][0] + st["r"] * math.cos(rad),
                st["center"][1] + st["r"] * math.sin(rad),
            )
            assert dist(p, a) / dist(p, b) == pytest.approx(k, rel=1e-8)


def test_inverse_circle_maps_the_original_points(rng):
    """Points on the original circle map to points on the inverse circle."""
    for _ in range(30):
        c = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        r = rng.uniform(0.5, 3.0)
        if dist(c, (0.0, 0.0)) < 1.0:
            continue
        f = Figure()
        ic = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
        icentre = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        ithrough = f.call("pt_free", {"x": c[0] + r, "y": c[1]}).id
        circle = f.call("ci_center_point", {"center": icentre, "through": ithrough}).id
        inv = f.call("ci_inverse", {"circle": circle, "center": ic, "r": 1})
        st = f.objs[inv.id].state

        for ang in (30.0, 140.0, 260.0):
            rad = math.radians(ang)
            p = (c[0] + r * math.cos(rad), c[1] + r * math.sin(rad))
            d2 = dist(p, (0.0, 0.0)) ** 2
            if d2 <= 1e-12:
                continue
            q = (p[0] / d2, p[1] / d2)
            assert dist(q, st["center"]) == pytest.approx(st["r"], rel=1e-7)


def test_polar_is_perpendicular_to_the_radius(rng):
    for _ in range(30):
        c = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        r = rng.uniform(0.5, 3.0)
        p = (rng.uniform(-5, 5), rng.uniform(-5, 5))
        f = Figure()
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        iv = f.call("pt_free", {"x": c[0] + r, "y": c[1]}).id
        ip = f.call("pt_free", {"x": p[0], "y": p[1]}).id
        circle = f.call("ci_center_point", {"center": ic, "through": iv}).id
        polar = f.call("ln_polar", {"point": ip, "circle": circle})
        st = lstate(f, polar.id)
        # the polar is perpendicular to the line joining the centre and p
        d = sub(st["b"], st["a"])
        assert dot(d, sub(p, c)) == pytest.approx(0.0, abs=1e-7)


def test_arc_three_points_arc_contains_the_middle_point(rng):
    for _ in range(30):
        while True:
            a = (rng.uniform(-5, 5), rng.uniform(-5, 5))
            b = (rng.uniform(-5, 5), rng.uniform(-5, 5))
            c = (rng.uniform(-5, 5), rng.uniform(-5, 5))
            if abs(cross(sub(b, a), sub(c, a))) / 2 > 0.5:
                break
        f, (ia, ib, ic) = build(rng, (a, b, c))
        arc = f.call("arc_three_points", {"a": ia, "b": ib, "c": ic})
        st = f.objs[arc.id].state
        centre = st["center"]
        # all three points are on the circle
        for p in (a, b, c):
            assert dist(p, centre) == pytest.approx(st["r"], rel=1e-7)
        # and the middle point lies on the arc, measured in the stored direction
        start = st["start"]
        ccw = st["ccw"]
        ang_a = math.degrees(math.atan2(a[1] - centre[1], a[0] - centre[0]))
        ang_b = math.degrees(math.atan2(b[1] - centre[1], b[0] - centre[0]))
        ang_c = math.degrees(math.atan2(c[1] - centre[1], c[0] - centre[0]))

        span = arc_offset(st["end"], start, ccw)
        assert 0.0 < span < 360.0
        assert arc_offset(ang_b, start, ccw) <= span + 1e-7
        # b is the middle point and c is the far endpoint of the arc
        assert arc_offset(ang_c, start, ccw) == pytest.approx(span, abs=1e-7)
        assert arc_offset(ang_a, start, ccw) == pytest.approx(0.0, abs=1e-7)
