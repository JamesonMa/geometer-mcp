import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError

TOL = 1e-9


def approx_point(state, x, y, tol=TOL):
    assert state["x"] == pytest.approx(x, abs=tol)
    assert state["y"] == pytest.approx(y, abs=tol)


def tri(*pts):
    """Build a figure with three free points, return (figure, ids)."""
    f = Figure()
    ids = [f.call("pt_free", {"x": p[0], "y": p[1]}).id for p in pts]
    return f, ids


def test_midpoint():
    f, (a, b) = tri((0, 0), (2, 4))
    m = f.call("pt_midpoint", {"a": a, "b": b})
    approx_point(m.state, 1.0, 2.0)


def test_centroid():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    g = f.call("pt_centroid", {"a": a, "b": b, "c": c})
    approx_point(g.state, 4 / 3, 1.0)


def test_circumcenter_of_right_triangle():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    o = f.call("pt_circumcenter", {"a": a, "b": b, "c": c})
    approx_point(o.state, 2.0, 1.5)


def test_circumcenter_of_collinear_points_is_degenerate():
    f, (a, b, c) = tri((0, 0), (1, 0), (2, 0))
    with pytest.raises(DegenerateError):
        f.call("pt_circumcenter", {"a": a, "b": b, "c": c})


def test_incenter_of_3_4_5_triangle():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    i = f.call("pt_incenter", {"a": a, "b": b, "c": c})
    approx_point(i.state, 1.0, 1.0)


def test_excenter_opposite_a():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    e = f.call("pt_excenter", {"a": a, "b": b, "c": c, "which": "A"})
    approx_point(e.state, 6.0, 6.0)


def test_excenter_opposite_b_and_c():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    eb = f.call("pt_excenter", {"a": a, "b": b, "c": c, "which": "B"})
    ec = f.call("pt_excenter", {"a": a, "b": b, "c": c, "which": "C"})
    approx_point(eb.state, -2.0, 2.0)
    approx_point(ec.state, 3.0, -3.0)


def test_orthocenter_of_right_triangle_is_the_right_angle_vertex():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    h = f.call("pt_orthocenter", {"a": a, "b": b, "c": c})
    approx_point(h.state, 0.0, 0.0)


def test_orthocenter_of_acute_triangle():
    f, (a, b, c) = tri((1, 2), (5, 1), (3, 6))
    h = f.call("pt_orthocenter", {"a": a, "b": b, "c": c})
    # the altitude from A is the line through A perpendicular to BC
    bc = (5 - 3, 1 - 6)
    v = (h.state["x"] - 1, h.state["y"] - 2)
    assert v[0] * bc[0] + v[1] * bc[1] == pytest.approx(0.0, abs=1e-9)
    ca = (1 - 3, 2 - 6)
    w = (h.state["x"] - 5, h.state["y"] - 1)
    assert w[0] * ca[0] + w[1] * ca[1] == pytest.approx(0.0, abs=1e-9)


def test_nine_point_center():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    n = f.call("pt_nine_point_center", {"a": a, "b": b, "c": c})
    approx_point(n.state, 1.0, 0.75)


def test_division_internal():
    f, (a, b) = tri((0, 0), (10, 0))
    p = f.call("pt_division", {"a": a, "b": b, "ratio": 1 / 3, "internal": True})
    approx_point(p.state, 2.5, 0.0)


def test_division_external():
    f, (a, b) = tri((0, 0), (10, 0))
    p = f.call("pt_division", {"a": a, "b": b, "ratio": 3, "internal": False})
    approx_point(p.state, 15.0, 0.0)


def test_foot_of_point_on_line():
    f = Figure()
    p = f.call("pt_free", {"x": 0.0, "y": 2.0})
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 1.0, "y": 0.0})
    line = f.call("ln_two_points", {"a": a, "b": b})
    foot = f.call("pt_foot", {"p": p, "line": line.id})
    approx_point(foot.state, 0.0, 0.0)


def test_point_on_line_parameter():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    line = f.call("ln_two_points", {"a": a, "b": b})
    m = f.call("pt_on_line", {"line": line.id, "t": 0.25})
    approx_point(m.state, 1.0, 0.0)


def test_point_on_segment_parameter():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    seg = f.call("seg_two_points", {"a": a, "b": b})
    m = f.call("pt_on_segment", {"seg": seg.id, "t": 0.5})
    approx_point(m.state, 2.0, 0.0)


def test_point_on_ray_parameter():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    ray = f.call("ray_two_points", {"a": a, "b": b})
    m = f.call("pt_on_ray", {"ray": ray.id, "t": 2.0})
    approx_point(m.state, 8.0, 0.0)


def test_point_on_circle_by_angle():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 2.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": c, "through": v})
    p = f.call("pt_on_circle", {"circle": circle.id, "angle": 90})
    approx_point(p.state, 0.0, 2.0)


def test_point_on_arc_parameter():
    f = Figure()
    a1 = f.call("pt_free", {"x": 1.0, "y": 0.0})
    a2 = f.call("pt_free", {"x": 0.0, "y": 1.0})
    a3 = f.call("pt_free", {"x": -1.0, "y": 0.0})
    arc = f.call("arc_three_points", {"a": a1, "b": a2, "c": a3})
    mid = f.call("pt_on_arc", {"arc": arc.id, "t": 0.5})
    approx_point(mid.state, 0.0, 1.0)


def test_arc_midpoint():
    f = Figure()
    a1 = f.call("pt_free", {"x": 1.0, "y": 0.0})
    a2 = f.call("pt_free", {"x": 0.0, "y": 1.0})
    a3 = f.call("pt_free", {"x": -1.0, "y": 0.0})
    arc = f.call("arc_three_points", {"a": a1, "b": a2, "c": a3})
    m = f.call("pt_arc_midpoint", {"arc": arc.id})
    approx_point(m.state, 0.0, 1.0)


def test_tangency_point_from_external_point():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": c, "through": v})
    p = f.call("pt_free", {"x": 2.0, "y": 0.0})
    t = f.call("pt_tangency", {"p": p, "circle": circle.id, "which": 0})
    approx_point(t.state, 0.5, math.sqrt(3) / 2)
    # the radius to the tangency point is perpendicular to the tangent
    rad = (t.state["x"] - 0.0, t.state["y"] - 0.0)
    tang = (t.state["x"] - 2.0, t.state["y"] - 0.0)
    assert rad[0] * tang[0] + rad[1] * tang[1] == pytest.approx(0.0, abs=1e-9)


def test_inverse_point_in_circle():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": c, "through": v})
    p = f.call("pt_free", {"x": 2.0, "y": 0.0})
    inv = f.call("pt_inverse", {"p": p, "circle": circle.id})
    approx_point(inv.state, 0.5, 0.0)


def test_pole_of_line():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": c, "through": v})
    a = f.call("pt_free", {"x": 2.0, "y": 0.0})
    b = f.call("pt_free", {"x": 2.0, "y": 1.0})
    line = f.call("ln_two_points", {"a": a, "b": b})
    pole = f.call("pt_pole", {"circle": circle.id, "line": line.id})
    approx_point(pole.state, 0.5, 0.0)


def test_harmonic_conjugate():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 2.0, "y": 0.0})
    c = f.call("pt_free", {"x": 3.0, "y": 0.0})
    d = f.call("pt_harmonic_conjugate", {"a": a, "b": b, "c": c})
    approx_point(d.state, 1.5, 0.0)


def test_fermat_point_of_equilateral_triangle_is_centroid():
    s = math.sqrt(3)
    f, (a, b, c) = tri((0, 0), (2, 0), (1, s))
    t = f.call("pt_fermat", {"a": a, "b": b, "c": c, "which": 1})
    approx_point(t.state, 1.0, s / 3)


def test_fermat_point_sees_120_degrees():
    f, (a, b, c) = tri((0, 0), (4, 0), (1, 3))
    t = f.call("pt_fermat", {"a": a, "b": b, "c": c, "which": 1})
    p = t.state
    for u, v in ((a, b), (b, c), (c, a)):
        pu = f.resolve(u).state
        pv = f.resolve(v).state
        v1 = (pu["x"] - p["x"], pu["y"] - p["y"])
        v2 = (pv["x"] - p["x"], pv["y"] - p["y"])
        cosang = (v1[0] * v2[0] + v1[1] * v2[1]) / (
            math.hypot(*v1) * math.hypot(*v2)
        )
        assert math.degrees(math.acos(max(-1.0, min(1.0, cosang)))) == pytest.approx(
            120.0, abs=1e-6
        )


def test_random_on_circle_is_deterministic_for_a_seed():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": c, "through": v})
    p1 = f.call("pt_random_on", {"obj": circle.id, "seed": 7})
    p2 = f.call("pt_random_on", {"obj": circle.id, "seed": 7})
    assert p1.state == p2.state
    assert math.hypot(p1.state["x"], p1.state["y"]) == pytest.approx(1.0, abs=1e-9)


# ---- extra triangle centers --------------------------------------------


def test_nagel_point():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    n = f.call("pt_nagel", {"a": a, "b": b, "c": c})
    approx_point(n.state, 2.0, 1.0)


def test_spieker_center():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    s = f.call("pt_spieker", {"a": a, "b": b, "c": c})
    approx_point(s.state, 1.5, 1.0)


def test_symmedian_point():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    s = f.call("pt_symmedian", {"a": a, "b": b, "c": c})
    approx_point(s.state, 36 / 50, 48 / 50)


def test_gergonne_point():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    g = f.call("pt_gergonne", {"a": a, "b": b, "c": c})
    approx_point(g.state, 8 / 11, 9 / 11)


def test_mittenpunkt_point():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    m = f.call("pt_mittenpunkt", {"a": a, "b": b, "c": c})
    approx_point(m.state, 36 / 22, 24 / 22)


def test_mittenpunkt_lies_on_excenter_to_midpoint_lines():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    m = f.call("pt_mittenpunkt", {"a": a, "b": b, "c": c}).state
    ea = f.call("pt_excenter", {"a": a, "b": b, "c": c, "which": "A"}).state
    mid_bc = f.call("pt_midpoint", {"a": b, "b": c}).state
    d1 = (mid_bc["x"] - ea["x"], mid_bc["y"] - ea["y"])
    d2 = (m["x"] - ea["x"], m["y"] - ea["y"])
    cross = d1[0] * d2[1] - d1[1] * d2[0]
    assert cross == pytest.approx(0.0, abs=1e-9)


def test_isogonal_conjugate_of_incenter_is_itself():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    i = f.call("pt_incenter", {"a": a, "b": b, "c": c})
    iso = f.call("pt_isogonal_conjugate", {"a": a, "b": b, "c": c, "p": i.id})
    approx_point(iso.state, i.state["x"], i.state["y"], tol=1e-6)


def test_isogonal_conjugate_of_circumcenter_is_orthocenter():
    # an acute triangle: the right-triangle case is degenerate because the
    # circumcentre then lies on a sideline
    f, (a, b, c) = tri((1, 2), (5, 1), (3, 6))
    o = f.call("pt_circumcenter", {"a": a, "b": b, "c": c})
    h = f.call("pt_orthocenter", {"a": a, "b": b, "c": c})
    iso = f.call("pt_isogonal_conjugate", {"a": a, "b": b, "c": c, "p": o.id})
    approx_point(iso.state, h.state["x"], h.state["y"], tol=1e-6)


def test_isogonal_conjugate_on_a_sideline_is_degenerate():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    o = f.call("pt_circumcenter", {"a": a, "b": b, "c": c})
    with pytest.raises(DegenerateError):
        f.call("pt_isogonal_conjugate", {"a": a, "b": b, "c": c, "p": o.id})


def test_isogonal_conjugate_of_centroid_is_symmedian_point():
    f, (a, b, c) = tri((0, 0), (4, 0), (0, 3))
    g = f.call("pt_centroid", {"a": a, "b": b, "c": c})
    sym = f.call("pt_symmedian", {"a": a, "b": b, "c": c})
    iso = f.call("pt_isogonal_conjugate", {"a": a, "b": b, "c": c, "p": g.id})
    approx_point(iso.state, sym.state["x"], sym.state["y"], tol=1e-6)


def test_similitude_center_of_two_circles():
    f = Figure()
    c1 = f.call("ci_center_radius", {"center": f.call("pt_free", {"x": 0.0, "y": 0.0}), "r": 1.0})
    c2 = f.call("ci_center_radius", {"center": f.call("pt_free", {"x": 5.0, "y": 0.0}), "r": 3.0})

    external = f.call("pt_similitude_center", {"c1": c1, "c2": c2})
    internal = f.call("pt_similitude_center", {"c1": c1, "c2": c2, "internal": True})

    assert external.state["x"] == pytest.approx(-2.5)
    assert external.state["y"] == pytest.approx(0.0)
    assert internal.state["x"] == pytest.approx(1.25)
    assert internal.state["y"] == pytest.approx(0.0)

    same = f.call("ci_center_radius", {"center": f.call("pt_free", {"x": 0.0, "y": 0.0}), "r": 1.0})
    with pytest.raises(DegenerateError):
        f.call("pt_similitude_center", {"c1": c1, "c2": same})


def test_brocard_points_satisfy_their_angle_definition():
    f = Figure()
    A = f.call("pt_free", {"x": 0.0, "y": 0.0})
    B = f.call("pt_free", {"x": 4.0, "y": 0.0})
    C = f.call("pt_free", {"x": 0.0, "y": 3.0})
    first = f.call("pt_brocard", {"a": A, "b": B, "c": C})
    second = f.call("pt_brocard", {"a": A, "b": B, "c": C, "which": 2})

    def angle_at(p, q, r):
        u = (p.state["x"] - q.state["x"], p.state["y"] - q.state["y"])
        v = (r.state["x"] - q.state["x"], r.state["y"] - q.state["y"])
        nu = math.hypot(*u)
        nv = math.hypot(*v)
        return math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / (nu * nv)))))

    w1 = angle_at(first, A, B)
    assert w1 == pytest.approx(angle_at(first, B, C), abs=TOL)
    assert w1 == pytest.approx(angle_at(first, C, A), abs=TOL)
    w2 = angle_at(second, A, C)
    assert w2 == pytest.approx(angle_at(second, C, B), abs=TOL)
    assert w2 == pytest.approx(angle_at(second, B, A), abs=TOL)
    assert w1 == pytest.approx(w2, abs=TOL)

    with pytest.raises(ValueError):
        f.call("pt_brocard", {"a": A, "b": B, "c": C, "which": 3})


def test_orthopole_is_concurrent_on_all_three_perpendiculars():
    f = Figure()
    A = f.call("pt_free", {"x": 0.3, "y": 0.7})
    B = f.call("pt_free", {"x": 5.1, "y": -0.4})
    C = f.call("pt_free", {"x": 1.9, "y": 4.2})
    P = f.call("pt_free", {"x": 0.0, "y": 0.0})
    Q = f.call("pt_free", {"x": 1.0, "y": 0.6})
    X = f.call("pt_orthopole", {"a": A, "b": B, "c": C, "p": P, "q": Q})

    from geometer_mcp import geom

    # X lies on the line through each foot perpendicular to the opposite side:
    # the perpendicular distance from X to that line is |dot(X - foot, side unit)|.
    x = (X.state["x"], X.state["y"])
    for vertex, u, v in ((A, B, C), (B, C, A), (C, A, B)):
        va = (vertex.state["x"], vertex.state["y"])
        uu = (u.state["x"], u.state["y"])
        vv = (v.state["x"], v.state["y"])
        pp = (P.state["x"], P.state["y"])
        qq = (Q.state["x"], Q.state["y"])
        foot = geom.project_point(va, pp, qq)
        side = geom.sub(vv, uu)
        unit = geom.unit(side)
        gap = abs(geom.dot(geom.sub(x, foot), unit))
        assert gap == pytest.approx(0.0, abs=1e-9)

    with pytest.raises(DegenerateError):
        f.call("pt_orthopole", {"a": A, "b": B, "c": C, "p": P, "q": P})


def test_isodynamic_points_lie_on_the_brocard_axis():
    f = Figure()
    A = f.call("pt_free", {"x": 0.0, "y": 0.0})
    B = f.call("pt_free", {"x": 5.0, "y": 0.0})
    C = f.call("pt_free", {"x": 1.0, "y": 4.0})
    O = f.call("pt_circumcenter", {"a": A, "b": B, "c": C})
    K = f.call("pt_symmedian", {"a": A, "b": B, "c": C})

    for which in (1, 2):
        point = f.call("pt_isodynamic", {"a": A, "b": B, "c": C, "which": which})
        check = f.call("pr_collinear", {"a": O, "b": K, "c": point})
        assert check.state["holds"] is True

    with pytest.raises(ValueError):
        f.call("pt_isodynamic", {"a": A, "b": B, "c": C, "which": 3})


def test_radical_center_has_equal_power_to_three_circles():
    f = Figure()
    circles = []
    for (cx, cy), r in (((0.0, 0.0), 1.0), ((4.0, 0.0), 2.0), ((1.0, 3.0), 1.5)):
        centre = f.call("pt_free", {"x": cx, "y": cy})
        circles.append(f.call("ci_center_radius", {"center": centre, "r": r}))
    point = f.call("pt_radical_center", {"c1": circles[0], "c2": circles[1], "c3": circles[2]})
    powers = [
        f.call("ms_power", {"p": point, "circle": circle}).state["value"]
        for circle in circles
    ]
    assert powers[0] == pytest.approx(powers[1], abs=1e-9)
    assert powers[0] == pytest.approx(powers[2], abs=1e-9)
