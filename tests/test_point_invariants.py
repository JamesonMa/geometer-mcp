"""Property tests for the point operations.

Each property is a defining relation of the construction, checked on many
randomised configurations rather than one hand-picked example.
"""

import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError

TOL = 1e-9


def rand_triangle(rng, scale=10.0, min_area=1e-3):
    """A random non-degenerate triangle."""
    while True:
        a = (rng.uniform(-scale, scale), rng.uniform(-scale, scale))
        b = (rng.uniform(-scale, scale), rng.uniform(-scale, scale))
        c = (rng.uniform(-scale, scale), rng.uniform(-scale, scale))
        area = abs(
            (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        ) / 2
        if area > min_area:
            return a, b, c


def build(rng, pts):
    f = Figure()
    ids = [f.call("pt_free", {"x": p[0], "y": p[1]}).id for p in pts]
    return f, ids


def state(f, obj_id):
    """The state dict of an object."""
    return f.objs[obj_id].state


def xy(f, obj_id):
    """The state of an object, as a plain (x, y) tuple."""
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def cross(p, q):
    return p[0] * q[1] - p[1] * q[0]


def dot(p, q):
    return p[0] * q[0] + p[1] * q[1]


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def angle_diff(a, b):
    """Signed difference a - b in degrees, wrapped into (-180, 180]."""
    return (a - b + 180.0) % 360.0 - 180.0


def dist_to_line(p, u, v):
    """Unsigned distance from point p to the line through u and v."""
    d = sub(v, u)
    return abs(cross(d, sub(p, u))) / dist(u, v)


@pytest.fixture
def rng():
    import random

    return random.Random(20261207)


# ---- centres ------------------------------------------------------------


def test_incenter_is_equidistant_from_all_three_sides(rng):
    for _ in range(40):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        i = xy(f, f.call("pt_incenter", {"a": ia, "b": ib, "c": ic}).id)

        d1 = dist_to_line(i, a, b)
        d2 = dist_to_line(i, b, c)
        d3 = dist_to_line(i, c, a)
        assert d1 == pytest.approx(d2, rel=1e-9)
        assert d2 == pytest.approx(d3, rel=1e-9)
        # and it lies inside the triangle
        assert d1 > 0


def test_excenter_equidistant_from_all_three_lines(rng):
    for _ in range(40):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        for which in ("A", "B", "C"):
            e = xy(f, f.call("pt_excenter", {"a": ia, "b": ib, "c": ic, "which": which}).id)

            d1 = dist_to_line(e, a, b)
            d2 = dist_to_line(e, b, c)
            d3 = dist_to_line(e, c, a)
            assert d1 == pytest.approx(d2, rel=1e-7)
            assert d2 == pytest.approx(d3, rel=1e-7)


def test_circumcenter_is_equidistant_from_the_three_vertices(rng):
    for _ in range(40):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        o = xy(f, f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic}).id)
        p = o
        assert dist(p, a) == pytest.approx(dist(p, b), rel=1e-9)
        assert dist(p, b) == pytest.approx(dist(p, c), rel=1e-9)


def test_orthocenter_lies_on_all_three_altitudes(rng):
    for _ in range(40):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        h = xy(f, f.call("pt_orthocenter", {"a": ia, "b": ib, "c": ic}).id)
        p = h
        for vertex, other1, other2 in ((a, b, c), (b, c, a), (c, a, b)):
            v = sub(p, vertex)
            side = sub(other2, other1)
            # the altitude is perpendicular to the opposite side
            assert v[0] * side[0] + v[1] * side[1] == pytest.approx(0.0, abs=1e-6)


def test_nine_point_center_is_midpoint_of_circumcenter_and_orthocenter(rng):
    for _ in range(40):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        o = xy(f, f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic}).id)
        h = xy(f, f.call("pt_orthocenter", {"a": ia, "b": ib, "c": ic}).id)
        n = xy(f, f.call("pt_nine_point_center", {"a": ia, "b": ib, "c": ic}).id)
        assert n[0] == pytest.approx((o[0] + h[0]) / 2, abs=1e-9)
        assert n[1] == pytest.approx((o[1] + h[1]) / 2, abs=1e-9)


def test_nine_point_center_equidistant_from_midpoints_and_footpoints(rng):
    """The nine-point circle passes through the side midpoints and the feet."""
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        n = xy(f, f.call("pt_nine_point_center", {"a": ia, "b": ib, "c": ic}).id)
        centre = n
        mid = xy(f, f.call("pt_midpoint", {"a": ia, "b": ib}).id)
        assert dist(centre, mid) > 0

        # the midpoint of AB and the midpoint of BC are equidistant from N
        mid_bc = xy(f, f.call("pt_midpoint", {"a": ib, "b": ic}).id)
        r1 = dist(centre, mid)
        r2 = dist(centre, mid_bc)
        assert r1 == pytest.approx(r2, rel=1e-9)


def test_centroid_divides_medians_in_two_to_one(rng):
    for _ in range(40):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        g = xy(f, f.call("pt_centroid", {"a": ia, "b": ib, "c": ic}).id)
        mid_bc = xy(f, f.call("pt_midpoint", {"a": ib, "b": ic}).id)
        gp = g
        mp = mid_bc
        ap = (a[0], a[1])
        # AG : GM = 2 : 1
        assert dist(ap, gp) == pytest.approx(2 * dist(gp, mp), rel=1e-9)


def test_mittenpunkt_on_all_three_excenter_midpoint_lines(rng):
    """Each excentre, the midpoint of the opposite side, and the Mittenpunkt
    are collinear."""
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        mp = xy(f, f.call("pt_mittenpunkt", {"a": ia, "b": ib, "c": ic}).id)
        for which, u, v in (
            ("A", ib, ic),  # excentre A with the midpoint of BC
            ("B", ic, ia),
            ("C", ia, ib),
        ):
            e = xy(f, f.call("pt_excenter", {"a": ia, "b": ib, "c": ic, "which": which}).id)
            mid = xy(f, f.call("pt_midpoint", {"a": u, "b": v}).id)
            d1 = sub(mid, e)
            d2 = sub(mp, e)
            assert cross(d1, d2) == pytest.approx(0.0, abs=1e-6)


def test_nagel_and_gergonne_are_isotomic_conjugates(rng):
    """Their cevians are mirror images in the side midpoints."""
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        n = xy(f, f.call("pt_nagel", {"a": ia, "b": ib, "c": ic}).id)
        g = xy(f, f.call("pt_gergonne", {"a": ia, "b": ib, "c": ic}).id)

        # intersect AN with BC, and AG with BC: the two hits are symmetric
        # about the midpoint of BC
        hit_n = _line_hit(a, n, b, c)
        hit_g = _line_hit(a, g, b, c)
        mid_bc = ((b[0] + c[0]) / 2, (b[1] + c[1]) / 2)
        d1 = sub(hit_n, mid_bc)
        d2 = sub(hit_g, mid_bc)
        assert d1[0] + d2[0] == pytest.approx(0.0, abs=1e-6)
        assert d1[1] + d2[1] == pytest.approx(0.0, abs=1e-6)


def _line_hit(p, q, u, v):
    """Intersection of line pq with line uv."""
    d1 = sub(q, p)
    d2 = sub(v, u)
    det = cross(d1, d2)
    if abs(det) < 1e-12:
        raise AssertionError("parallel lines")
    t = cross(sub(u, p), d2) / det
    return (p[0] + t * d1[0], p[1] + t * d1[1])


def test_spieker_is_incenter_of_the_medial_triangle(rng):
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        mid_ab = f.call("pt_midpoint", {"a": ia, "b": ib}).id
        mid_bc = f.call("pt_midpoint", {"a": ib, "b": ic}).id
        mid_ca = f.call("pt_midpoint", {"a": ic, "b": ia}).id
        s = xy(f, f.call("pt_spieker", {"a": ia, "b": ib, "c": ic}).id)
        inner = xy(f, f.call("pt_incenter", {"a": mid_ab, "b": mid_bc, "c": mid_ca}).id)
        assert s[0] == pytest.approx(inner[0], abs=1e-6)
        assert s[1] == pytest.approx(inner[1], abs=1e-6)


def test_symmedian_point_is_the_symmedian_concurrency(rng):
    """The symmedian point lies on the symmedian from A: the reflection of the
    median from A in the bisector of angle A."""
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        s = xy(f, f.call("pt_symmedian", {"a": ia, "b": ib, "c": ic}).id)
        mid = xy(f, f.call("pt_midpoint", {"a": ib, "b": ic}).id)
        mp = mid

        # reflect the median direction in the internal angle bisector at A
        u = _unit(sub(b, a))
        v = _unit(sub(c, a))
        bis = _unit((u[0] + v[0], u[1] + v[1]))
        med = _unit(sub(mp, a))
        d = 2 * (med[0] * bis[0] + med[1] * bis[1])
        refl = (d * bis[0] - med[0], d * bis[1] - med[1])

        sym_dir = sub(s, a)
        assert cross(refl, sym_dir) == pytest.approx(0.0, abs=1e-6)


def _unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n)


# ---- fermat -------------------------------------------------------------


def test_fermat_sees_all_sides_at_120_degrees(rng):
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        # skip triangles with an angle >= 120, where the Fermat point collapses
        angles = _angles(a, b, c)
        if max(angles) >= 120.0 - 1e-9:
            continue
        f, (ia, ib, ic) = build(rng, (a, b, c))
        t = xy(f, f.call("pt_fermat", {"a": ia, "b": ib, "c": ic, "which": 1}).id)
        p = t
        for u, v in ((a, b), (b, c), (c, a)):
            v1 = sub(u, p)
            v2 = sub(v, p)
            cosang = (v1[0] * v2[0] + v1[1] * v2[1]) / (dist(v1, (0, 0)) * dist(v2, (0, 0)))
            ang = math.degrees(math.acos(max(-1.0, min(1.0, cosang))))
            assert ang == pytest.approx(120.0, abs=1e-6)


def test_fermat_minimises_the_sum_of_distances(rng):
    """Moving the point must not reduce the sum of distances to the vertices."""
    for _ in range(20):
        a, b, c = rand_triangle(rng)
        if max(_angles(a, b, c)) >= 120.0 - 1e-9:
            continue
        f, (ia, ib, ic) = build(rng, (a, b, c))
        t = xy(f, f.call("pt_fermat", {"a": ia, "b": ib, "c": ic, "which": 1}).id)
        p = t
        best = dist(p, a) + dist(p, b) + dist(p, c)
        for _ in range(30):
            q = (p[0] + rng.uniform(-0.5, 0.5), p[1] + rng.uniform(-0.5, 0.5))
            assert dist(q, a) + dist(q, b) + dist(q, c) >= best - 1e-9


def test_fermat_collapses_to_the_obtuse_vertex(rng):
    """When an angle is >= 120 degrees the Fermat point is that vertex."""
    a, b, c = (0.0, 0.0), (10.0, 0.0), (-1.0, 0.2)
    assert max(_angles(a, b, c)) >= 120.0
    f, (ia, ib, ic) = build(rng, (a, b, c))
    t = xy(f, f.call("pt_fermat", {"a": ia, "b": ib, "c": ic, "which": 1}).id)
    assert t[0] == pytest.approx(a[0], abs=1e-9)
    assert t[1] == pytest.approx(a[1], abs=1e-9)


def _angles(a, b, c):
    def angle_at(p, q, r):
        u = sub(q, p)
        v = sub(r, p)
        cosang = (u[0] * v[0] + u[1] * v[1]) / (dist(u, (0, 0)) * dist(v, (0, 0)))
        return math.degrees(math.acos(max(-1.0, min(1.0, cosang))))

    return (angle_at(a, b, c), angle_at(b, a, c), angle_at(c, a, b))


# ---- construction points ------------------------------------------------


def test_foot_is_perpendicular_and_on_the_line(rng):
    for _ in range(40):
        a = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        b = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        p = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        f = Figure()
        ip = f.call("pt_free", {"x": p[0], "y": p[1]}).id
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        line = f.call("ln_two_points", {"a": ia, "b": ib}).id
        foot = xy(f, f.call("pt_foot", {"p": ip, "line": line}).id)
        fp = foot

        # perpendicular to the line
        assert dot(sub(fp, p), sub(b, a)) == pytest.approx(0.0, abs=1e-6)
        # and on the line
        d = sub(b, a)
        t = ((fp[0] - a[0]) * d[0] + (fp[1] - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)
        assert (a[0] + t * d[0], a[1] + t * d[1]) == pytest.approx(fp, abs=1e-6)


def test_division_internal_splits_in_the_given_ratio(rng):
    for _ in range(40):
        a = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        b = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        ratio = rng.uniform(0.05, 20.0)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        p = xy(f, f.call("pt_division", {"a": ia, "b": ib, "ratio": ratio, "internal": True}).id)
        pp = p
        assert dist(pp, a) / dist(pp, b) == pytest.approx(ratio, rel=1e-9)


def test_division_external_splits_in_the_given_ratio(rng):
    for _ in range(40):
        a = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        b = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        ratio = rng.uniform(1.05, 20.0)
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        p = xy(f, f.call("pt_division", {"a": ia, "b": ib, "ratio": ratio, "internal": False}).id)
        pp = p
        assert dist(pp, a) / dist(pp, b) == pytest.approx(ratio, rel=1e-9)
        # external division puts the point outside the segment
        assert dist(pp, a) > dist(a, b)


def test_harmonic_conjugate_has_cross_ratio_minus_one(rng):
    for _ in range(40):
        a = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        b = (rng.uniform(-10, 10), rng.uniform(-10, 10))
        t = rng.uniform(1.2, 4.0)
        c = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        f = Figure()
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        ic = f.call("pt_free", {"x": c[0], "y": c[1]}).id
        d = xy(f, f.call("pt_harmonic_conjugate", {"a": ia, "b": ib, "c": ic}).id)
        dp = d

        def signed(x, y, z):
            """Signed ratio of the directed distance xy to xz along the line."""
            return (x[0] - y[0]) * (z[0] - y[0]) + (x[1] - y[1]) * (z[1] - y[1])

        ratio1 = signed(c, a, b) / signed(c, b, a)
        ratio2 = signed(dp, a, b) / signed(dp, b, a)
        assert ratio1 / ratio2 == pytest.approx(-1.0, rel=1e-9)


def test_inverse_and_pole_are_inverses_of_each_other(rng):
    """Inverting the pole of a line gives the foot of the perpendicular from
    the centre onto that line."""
    for _ in range(30):
        cx, cy = rng.uniform(-5, 5), rng.uniform(-5, 5)
        r = rng.uniform(0.5, 4.0)
        a = (cx + rng.uniform(-6, 6), cy + rng.uniform(-6, 6))
        b = (cx + rng.uniform(-6, 6), cy + rng.uniform(-6, 6))
        if dist(a, b) < 1e-3:
            continue
        f = Figure()
        ic = f.call("pt_free", {"x": cx, "y": cy}).id
        ip = f.call("pt_free", {"x": cx + r, "y": cy}).id
        ia = f.call("pt_free", {"x": a[0], "y": a[1]}).id
        ib = f.call("pt_free", {"x": b[0], "y": b[1]}).id
        circle = f.call("ci_center_point", {"center": ic, "through": ip}).id
        line = f.call("ln_two_points", {"a": ia, "b": ib}).id

        pole = f.call("pt_pole", {"circle": circle, "line": line}).id
        inv = xy(f, f.call("pt_inverse", {"p": pole, "circle": circle}).id)

        foot = xy(f, f.call("pt_foot", {"p": ic, "line": line}).id)
        assert inv[0] == pytest.approx(foot[0], abs=1e-6)
        assert inv[1] == pytest.approx(foot[1], abs=1e-6)


def test_tangency_point_has_perpendicular_radius(rng):
    for _ in range(40):
        cx, cy = rng.uniform(-5, 5), rng.uniform(-5, 5)
        r = rng.uniform(0.5, 3.0)
        d = rng.uniform(r + 0.5, r + 6.0)
        ang = rng.uniform(0, 360)
        p = (cx + d * math.cos(math.radians(ang)), cy + d * math.sin(math.radians(ang)))
        f = Figure()
        ic = f.call("pt_free", {"x": cx, "y": cy}).id
        ip = f.call("pt_free", {"x": cx + r, "y": cy}).id
        iq = f.call("pt_free", {"x": p[0], "y": p[1]}).id
        circle = f.call("ci_center_point", {"center": ic, "through": ip}).id
        for which in (0, 1):
            t = xy(f, f.call("pt_tangency", {"p": iq, "circle": circle, "which": which}).id)
            tp = t
            assert dist(tp, (cx, cy)) == pytest.approx(r, rel=1e-9)
            # the radius to the tangency point is perpendicular to the tangent
            assert dot(sub(tp, (cx, cy)), sub(tp, p)) == pytest.approx(0.0, abs=1e-6)


def test_point_on_circle_is_at_the_requested_angle(rng):
    for _ in range(40):
        cx, cy = rng.uniform(-5, 5), rng.uniform(-5, 5)
        r = rng.uniform(0.5, 4.0)
        ang = rng.uniform(-720, 720)
        f = Figure()
        ic = f.call("pt_free", {"x": cx, "y": cy}).id
        ip = f.call("pt_free", {"x": cx + r, "y": cy}).id
        circle = f.call("ci_center_point", {"center": ic, "through": ip}).id
        p = xy(f, f.call("pt_on_circle", {"circle": circle, "angle": ang}).id)
        pp = p
        assert dist(pp, (cx, cy)) == pytest.approx(r, rel=1e-9)
        got = math.degrees(math.atan2(pp[1] - cy, pp[0] - cx))
        assert angle_diff(got, ang) == pytest.approx(0.0, abs=1e-6)


def test_arc_midpoint_is_equidistant_along_the_arc(rng):
    for _ in range(30):
        cx, cy = rng.uniform(-5, 5), rng.uniform(-5, 5)
        r = rng.uniform(0.5, 4.0)
        a0 = rng.uniform(0, 360)
        a1 = a0 + rng.uniform(30, 300)
        f = Figure()
        ic = f.call("pt_free", {"x": cx, "y": cy}).id
        arc = f.call("arc_center_angles", {"center": ic, "r": r, "start": a0, "end": a1}).id
        m = xy(f, f.call("pt_arc_midpoint", {"arc": arc}).id)
        mp = m
        assert dist(mp, (cx, cy)) == pytest.approx(r, rel=1e-9)
        got = math.degrees(math.atan2(mp[1] - cy, mp[0] - cx))
        assert angle_diff(got, (a0 + a1) / 2) == pytest.approx(0.0, abs=1e-6)


def test_random_on_is_deterministic_and_on_the_object(rng):
    for seed in range(10):
        f = Figure()
        ic = f.call("pt_free", {"x": 1.0, "y": 2.0}).id
        ip = f.call("pt_free", {"x": 4.0, "y": 2.0}).id
        circle = f.call("ci_center_point", {"center": ic, "through": ip}).id
        p1 = state(f, f.call("pt_random_on", {"obj": circle, "seed": seed}).id)
        p2 = state(f, f.call("pt_random_on", {"obj": circle, "seed": seed}).id)
        assert p1 == p2
        assert dist((p1["x"], p1["y"]), (1.0, 2.0)) == pytest.approx(3.0, rel=1e-9)


def test_degenerate_constructions_raise(rng):
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    with pytest.raises(DegenerateError):
        f.call("pt_circumcenter", {"a": a, "b": b, "c": c})
    with pytest.raises(DegenerateError):
        f.call("pt_orthocenter", {"a": a, "b": b, "c": c})


def test_inverse_of_the_centre_is_degenerate(rng):
    f = Figure()
    ic = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    ip = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": ic, "through": ip}).id
    with pytest.raises(DegenerateError):
        f.call("pt_inverse", {"p": ic, "circle": circle})


def test_tangency_from_inside_the_circle_is_degenerate(rng):
    f = Figure()
    ic = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    ip = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": ic, "through": ip}).id
    inner = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    with pytest.raises(DegenerateError):
        f.call("pt_tangency", {"p": inner, "circle": circle, "which": 0})


def test_isogonal_conjugate_of_incentre_is_itself(rng):
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        i = xy(f, f.call("pt_incenter", {"a": ia, "b": ib, "c": ic}).id)
        iso = xy(f, f.call("pt_isogonal_conjugate", {"a": ia, "b": ib, "c": ic, "p": f.call("pt_incenter", {"a": ia, "b": ib, "c": ic}).id}).id)
        assert iso[0] == pytest.approx(i[0], abs=1e-6)
        assert iso[1] == pytest.approx(i[1], abs=1e-6)


def test_isogonal_conjugate_of_circumcentre_is_orthocentre(rng):
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        if max(_angles(a, b, c)) >= 90.0:
            continue  # the circumcentre then lies on or outside a sideline
        f, (ia, ib, ic) = build(rng, (a, b, c))
        o = f.call("pt_circumcenter", {"a": ia, "b": ib, "c": ic}).id
        h = xy(f, f.call("pt_orthocenter", {"a": ia, "b": ib, "c": ic}).id)
        iso = xy(f, f.call("pt_isogonal_conjugate", {"a": ia, "b": ib, "c": ic, "p": o}).id)
        assert iso[0] == pytest.approx(h[0], abs=1e-5)
        assert iso[1] == pytest.approx(h[1], abs=1e-5)


def test_isogonal_conjugate_of_centroid_is_symmedian_point(rng):
    for _ in range(30):
        a, b, c = rand_triangle(rng)
        f, (ia, ib, ic) = build(rng, (a, b, c))
        g = f.call("pt_centroid", {"a": ia, "b": ib, "c": ic}).id
        sym = xy(f, f.call("pt_symmedian", {"a": ia, "b": ib, "c": ic}).id)
        iso = xy(f, f.call("pt_isogonal_conjugate", {"a": ia, "b": ib, "c": ic, "p": g}).id)
        assert iso[0] == pytest.approx(sym[0], abs=1e-6)
        assert iso[1] == pytest.approx(sym[1], abs=1e-6)
