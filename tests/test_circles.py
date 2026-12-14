import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError

TOL = 1e-9


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def make(*pts):
    f = Figure()
    ids = [f.call("pt_free", {"x": p[0], "y": p[1]}).id for p in pts]
    return f, ids


def test_incircle_of_a_3_4_5_triangle():
    f, (a, b, c) = make((0, 0), (4, 0), (0, 3))
    inc = f.call("ci_incircle", {"a": a, "b": b, "c": c})
    st = f.objs[inc.id].state
    # inradius of a 3-4-5 triangle is 1
    assert st["r"] == pytest.approx(1.0, rel=1e-9)
    assert dist(st["center"], (1.0, 1.0)) == pytest.approx(0.0, abs=1e-9)


def test_excircle_opposite_a():
    f, (a, b, c) = make((0, 0), (4, 0), (0, 3))
    exc = f.call("ci_excircle", {"a": a, "b": b, "c": c, "which": "A"})
    st = f.objs[exc.id].state
    # the A-exradius is area / (s - a) = 6 / 1 = 6
    assert st["r"] == pytest.approx(6.0, rel=1e-9)
    assert dist(st["center"], (6.0, 6.0)) == pytest.approx(0.0, abs=1e-9)


def test_nine_point_circle_passes_through_the_midpoints():
    f, (a, b, c) = make((0, 0), (4, 0), (0, 3))
    npc = f.call("ci_nine_point", {"a": a, "b": b, "c": c})
    st = f.objs[npc.id].state
    mid = f.call("pt_midpoint", {"a": a, "b": b}).id
    m = xy(f, mid)
    assert dist(m, st["center"]) == pytest.approx(st["r"], rel=1e-9)


def test_apollonius_circle():
    """The locus of points P with PA / PB = k is a circle."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    k = 2.0
    circ = f.call("ci_apollonius", {"a": a, "b": b, "ratio": k})
    st = f.objs[circ.id].state

    # the centre divides AB externally in the ratio k^2
    centre_x = k * k * 4.0 / (k * k - 1.0)
    assert st["center"][0] == pytest.approx(centre_x, rel=1e-9)
    # the radius is d*k / |k^2 - 1|
    assert st["r"] == pytest.approx(4.0 * k / abs(k * k - 1.0), rel=1e-9)

    # and points on it satisfy the ratio
    for k_ang in (30.0, 100.0, 200.0):
        ang = math.radians(k_ang)
        p = (
            st["center"][0] + st["r"] * math.cos(ang),
            st["center"][1] + st["r"] * math.sin(ang),
        )
        assert dist(p, (0.0, 0.0)) / dist(p, (4.0, 0.0)) == pytest.approx(k, rel=1e-9)


def test_inverse_circle_of_a_circle_through_the_centre():
    """Inverting a circle that passes through the inversion centre gives a line."""
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    centre = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    through = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": centre, "through": through}).id
    with pytest.raises(DegenerateError):
        f.call("ci_inverse", {"circle": circle, "center": c, "r": 1})


def test_inverse_circle_of_a_circle_away_from_the_centre():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    centre = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    through = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": centre, "through": through}).id
    inv = f.call("ci_inverse", {"circle": circle, "center": c, "r": 1})
    st = f.objs[inv.id].state
    # the circle has centre (2,0) radius 1; inverting in the unit circle at the
    # origin gives centre (2/3, 0) and radius 1/3
    assert st["center"][0] == pytest.approx(2 / 3, rel=1e-9)
    assert st["r"] == pytest.approx(1 / 3, rel=1e-9)


def test_inverse_circle_maps_each_point_of_the_circle(rng=None):
    """Every point of the original circle maps onto the inverse circle."""
    import math

    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    centre = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    through = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": centre, "through": through}).id
    inv = f.call("ci_inverse", {"circle": circle, "center": c, "r": 1})
    st = f.objs[inv.id].state

    for ang in (0.0, 0.7, 2.1, 4.4):
        p = (2.0 + math.cos(ang), math.sin(ang))
        d2 = p[0] ** 2 + p[1] ** 2
        q = (p[0] / d2, p[1] / d2)
        d = math.hypot(q[0] - st["center"][0], q[1] - st["center"][1])
        assert d == pytest.approx(st["r"], rel=1e-8)


def test_circle_tangent_to_two_lines():
    """A circle inscribed in an angle touches both sides."""
    f = Figure()
    v = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    a = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    l1 = f.call("ln_two_points", {"a": v, "b": a}).id
    l2 = f.call("ln_two_points", {"a": v, "b": c}).id

    circ = f.call("ci_tangent_two_lines", {"l1": l1, "l2": l2, "through": a})
    st = f.objs[circ.id].state
    centre = st["center"]
    # equidistant from both lines
    d1 = abs(centre[1])  # distance to the x-axis
    d2 = abs(centre[0])  # distance to the y-axis
    assert d1 == pytest.approx(d2, rel=1e-9)
    assert d1 == pytest.approx(st["r"], rel=1e-9)


def test_arc_through_three_points_contains_the_middle_one():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    c = f.call("pt_free", {"x": -1.0, "y": 0.0}).id
    arc = f.call("arc_three_points", {"a": a, "b": b, "c": c})
    st = f.objs[arc.id].state
    # the upper semicircle: start 0 degrees, end 180 degrees
    assert st["start"] == pytest.approx(0.0, abs=1e-9)
    assert st["end"] == pytest.approx(180.0, abs=1e-9)
    assert st["r"] == pytest.approx(1.0, rel=1e-9)


def test_arc_through_three_points_in_the_lower_half():
    f = Figure()
    a = f.call("pt_free", {"x": -1.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 0.0, "y": -1.0}).id
    c = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    arc = f.call("arc_three_points", {"a": a, "b": b, "c": c})
    st = f.objs[arc.id].state
    # from 180 to 360 going counterclockwise
    assert st["start"] == pytest.approx(180.0, abs=1e-9)
    assert st["end"] == pytest.approx(360.0, abs=1e-9)


def test_arc_angles_that_wrap_through_zero_use_the_ccw_sweep():
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    arc = f.call(
        "arc_center_angles",
        {"center": centre, "r": 1.0, "start": 350.0, "end": 10.0},
    )
    st = f.objs[arc.id].state
    assert st["end"] == pytest.approx(370.0)

    middle = f.call("pt_on_arc", {"arc": arc, "t": 0.5})
    assert dist(xy(f, middle.id), (1.0, 0.0)) < 1e-9

    measure = f.call("ms_arc_measure", {"arc": arc})
    assert measure.state["value"] == pytest.approx(20.0)


def test_diameter_circle():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    circ = f.call("ci_diameter", {"a": a, "b": b})
    st = f.objs[circ.id].state
    assert st["center"] == pytest.approx((2.0, 0.0), abs=1e-9)
    assert st["r"] == pytest.approx(2.0, rel=1e-9)


def test_circle_through_three_points():
    f, (a, b, c) = make((0, 0), (4, 0), (0, 3))
    circ = f.call("ci_through3", {"a": a, "b": b, "c": c})
    st = f.objs[circ.id].state
    for p in ((0, 0), (4, 0), (0, 3)):
        assert dist(p, st["center"]) == pytest.approx(st["r"], rel=1e-9)


def test_collinear_points_have_no_circumcircle():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    with pytest.raises(DegenerateError):
        f.call("ci_through3", {"a": a, "b": b, "c": c})


def test_arc_length_is_radius_times_radians():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    arc = f.call("arc_center_angles", {"center": c, "r": 2.0, "start": 0.0, "end": 90.0})
    length = f.call("ms_arc_length", {"arc": arc})
    assert length.state["value"] == pytest.approx(3.141592653589793)
    assert length.state["kind"] == "number"
