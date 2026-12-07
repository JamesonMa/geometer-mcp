import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError

TOL = 1e-9


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def line_state(f, obj_id):
    return f.objs[obj_id].state


def cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def dot(p, q):
    return p[0] * q[0] + p[1] * q[1]


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def make(*pts):
    f = Figure()
    ids = [f.call("pt_free", {"x": p[0], "y": p[1]}).id for p in pts]
    return f, ids


def test_parallel_line():
    f, (a, b, p) = make((0, 0), (1, 0), (0, 3))
    line = f.call("ln_two_points", {"a": a, "b": b})
    par = f.call("ln_parallel", {"through": p, "line": line.id})
    st = line_state(f, par.id)
    # the parallel line passes through p and has the same direction
    assert cross(sub(st["b"], st["a"]), (1.0, 0.0)) == pytest.approx(0.0, abs=1e-9)
    # one of the two defining points is p itself
    assert min(dist(st["a"], (0, 3)), dist(st["b"], (0, 3))) == pytest.approx(0.0, abs=1e-9)


def test_perpendicular_line():
    f, (a, b, p) = make((0, 0), (1, 0), (0, 3))
    line = f.call("ln_two_points", {"a": a, "b": b})
    perp = f.call("ln_perpendicular", {"through": p, "line": line.id})
    st = line_state(f, perp.id)
    d = sub(st["b"], st["a"])
    assert dot(d, (1.0, 0.0)) == pytest.approx(0.0, abs=1e-9)
    assert min(dist(st["a"], (0, 3)), dist(st["b"], (0, 3))) == pytest.approx(0.0, abs=1e-9)


def test_perpendicular_bisector():
    f, (a, b) = make((0, 0), (4, 0))
    pb = f.call("ln_perp_bisector", {"a": a, "b": b})
    st = line_state(f, pb.id)
    # the midpoint of ab lies on the line
    mid = (2.0, 0.0)
    d = sub(st["b"], st["a"])
    t = dot(sub(mid, st["a"]), d) / dot(d, d)
    closest = (st["a"][0] + t * d[0], st["a"][1] + t * d[1])
    assert closest == pytest.approx(mid, abs=1e-9)
    # and it is perpendicular to ab
    assert dot(d, (4.0, 0.0)) == pytest.approx(0.0, abs=1e-9)


def test_angle_bisector_of_a_right_angle():
    f, (v, a, c) = make((0, 0), (1, 0), (0, 1))
    bis = f.call("ln_angle_bisector", {"vertex": v, "a": a, "c": c})
    st = line_state(f, bis.id)
    d = geom_unit(sub(st["b"], st["a"]))
    # the internal bisector of the first quadrant points at 45 degrees
    assert abs(d[0]) == pytest.approx(abs(d[1]), rel=1e-9)
    assert d[0] > 0 and d[1] > 0


def geom_unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n)


def test_internal_bisector_makes_equal_angles():
    f = Figure()
    v = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    a = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 1.0, "y": 2.0}).id
    bis = f.call("ln_angle_bisector", {"vertex": v, "a": a, "c": c})
    st = line_state(f, bis.id)
    # a point on the bisector is equidistant from the two sides
    q = st["a"]
    da = abs(cross(sub((3.0, 0.0), (0.0, 0.0)), sub(q, (0.0, 0.0)))) / dist((0.0, 0.0), (3.0, 0.0))
    dc = abs(cross(sub((1.0, 2.0), (0.0, 0.0)), sub(q, (0.0, 0.0)))) / dist((0.0, 0.0), (1.0, 2.0))
    assert da == pytest.approx(dc, rel=1e-7)


def test_external_bisector_is_perpendicular_to_the_internal_one():
    f, (v, a, c) = make((0, 0), (1, 0), (0, 1))
    inner = f.call("ln_angle_bisector", {"vertex": v, "a": a, "c": c})
    outer = f.call("ln_angle_bisector_ext", {"vertex": v, "a": a, "c": c})
    si, so = line_state(f, inner.id), line_state(f, outer.id)
    assert dot(sub(si["b"], si["a"]), sub(so["b"], so["a"])) == pytest.approx(0.0, abs=1e-9)


def test_line_at_angle_through_a_point():
    f, (p,) = make((2, 3))
    line = f.call("ln_at_angle", {"through": p, "angle": 0})
    st = line_state(f, line.id)
    d = geom_unit(sub(st["b"], st["a"]))
    assert abs(d[1]) == pytest.approx(0.0, abs=1e-9)
    assert abs(d[0]) == pytest.approx(1.0, abs=1e-9)


def test_tangent_at_a_point_of_a_circle():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    on = f.call("pt_on_circle", {"circle": circle, "angle": 0}).id
    tang = f.call("ln_tangent_at", {"point": on, "circle": circle})
    st = line_state(f, tang.id)
    # the tangent at (2,0) is vertical
    d = sub(st["b"], st["a"])
    assert abs(d[0]) == pytest.approx(0.0, abs=1e-9)
    assert abs(d[1]) == pytest.approx(1.0, abs=1e-9)


def test_tangents_from_an_external_point():
    f = Figure()
    c = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 8.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    p = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    tangents = f.call("ln_tangents_from", {"p": p, "circle": circle})
    lines = tangents.state["lines"]
    assert len(lines) == 2

    for st in lines:
        # the line passes through p
        d = sub(st["b"], st["a"])
        assert abs(cross(d, sub(st["a"], (0.0, 0.0)))) == pytest.approx(0.0, abs=1e-7)
        # and is tangent: the distance from the centre to the line is the radius
        n = geom_unit((d[1], -d[0]))
        assert abs(dot(n, sub(st["a"], (5.0, 0.0)))) == pytest.approx(3.0, rel=1e-9)
        # the tangent segment from p to the touchpoint has length
        # sqrt(d^2 - r^2) = sqrt(25 - 9) = 4
        touch = st["b"] if dist(st["b"], (0.0, 0.0)) > 1e-9 else st["a"]
        assert dist(touch, (0.0, 0.0)) == pytest.approx(4.0, rel=1e-9)
        assert dist(touch, (5.0, 0.0)) == pytest.approx(3.0, rel=1e-9)


def foot_of(a, b, p):
    d = sub(b, a)
    t = dot(sub(p, a), d) / dot(d, d)
    return (a[0] + t * d[0], a[1] + t * d[1])


def test_tangents_from_a_point_inside_the_circle_is_degenerate():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    p = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    with pytest.raises(DegenerateError):
        f.call("ln_tangents_from", {"p": p, "circle": circle})


def test_radical_axis_of_two_equal_circles():
    f = Figure()
    c1 = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c2 = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    k1 = f.call("ci_center_point", {"center": c1, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c2, "through": v2}).id
    ra = f.call("ln_radical_axis", {"c1": k1, "c2": k2})
    st = line_state(f, ra.id)
    # the radical axis is the vertical line x = 2
    for x in (st["a"][0], st["b"][0]):
        assert x == pytest.approx(2.0, abs=1e-9)


def test_radical_axis_powers_are_equal():
    f = Figure()
    c1 = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    c2 = f.call("pt_free", {"x": 3.0, "y": 1.0}).id
    v1 = f.call("pt_free", {"x": 1.5, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 4.0, "y": 1.0}).id
    k1 = f.call("ci_center_point", {"center": c1, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c2, "through": v2}).id
    ra = f.call("ln_radical_axis", {"c1": k1, "c2": k2})
    st = line_state(f, ra.id)

    k1s, k2s = f.objs[k1].state, f.objs[k2].state

    def power(circle, p):
        return dist(p, circle["center"]) ** 2 - circle["r"] ** 2

    for p in (st["a"], st["b"]):
        assert power(k1s, p) == pytest.approx(power(k2s, p), rel=1e-9)


def test_line_of_centres():
    f = Figure()
    c1 = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    c2 = f.call("pt_free", {"x": 4.0, "y": 2.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 5.0, "y": 2.0}).id
    k1 = f.call("ci_center_point", {"center": c1, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c2, "through": v2}).id
    lc = f.call("ln_centers", {"c1": k1, "c2": k2})
    st = line_state(f, lc.id)
    assert min(dist(st["a"], (0, 0)), dist(st["b"], (0, 0))) == pytest.approx(0.0, abs=1e-9)


def test_common_tangents_of_two_disjoint_circles():
    f = Figure()
    c1 = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    c2 = f.call("pt_free", {"x": 10.0, "y": 0.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 11.0, "y": 0.0}).id
    k1 = f.call("ci_center_point", {"center": c1, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c2, "through": v2}).id
    tangents = f.call("ln_common_tangents", {"c1": k1, "c2": k2})
    lines = tangents.state["lines"]
    assert len(lines) == 4  # two external and two internal
    for st in lines:
        d = sub(st["b"], st["a"])
        n = geom_unit((d[1], -d[0]))
        assert abs(dot(n, sub(st["a"], (0.0, 0.0)))) == pytest.approx(1.0, rel=1e-9)
        assert abs(dot(n, sub(st["a"], (10.0, 0.0)))) == pytest.approx(1.0, rel=1e-9)


def test_polar_of_a_point_with_respect_to_a_circle():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    p = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    polar = f.call("ln_polar", {"point": p, "circle": circle})
    st = line_state(f, polar.id)
    # for the unit circle the polar of (2,0) is the line x = 1/2
    for x in (st["a"][0], st["b"][0]):
        assert x == pytest.approx(0.5, abs=1e-9)
