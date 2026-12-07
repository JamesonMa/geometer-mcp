"""Tests for the measurement operations.

Every measurement returns a value; the ones that can be checked against a
known answer are checked against that answer.
"""

import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError

TOL = 1e-9


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def build():
    """A labelled 3-4-5 right triangle plus some extra objects."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    for obj, name in ((a, "A"), (b, "B"), (c, "C")):
        f.set_label(obj.id, name)
    return f, {"A": a.id, "B": b.id, "C": c.id}


def test_distance():
    f, ids = build()
    d = f.call("ms_distance", {"a": ids["A"], "b": ids["B"]})
    assert d.state["value"] == pytest.approx(4.0, abs=TOL)
    assert d.state["kind"] == "number"


def test_distance_is_symmetric():
    f, ids = build()
    d1 = f.call("ms_distance", {"a": ids["A"], "b": ids["B"]}).state["value"]
    d2 = f.call("ms_distance", {"a": ids["B"], "b": ids["A"]}).state["value"]
    assert d1 == pytest.approx(d2, abs=TOL)


def test_length_of_a_segment():
    f, ids = build()
    seg = f.call("seg_two_points", {"a": ids["A"], "b": ids["B"]})
    length = f.call("ms_length", {"obj": seg.id})
    assert length.state["value"] == pytest.approx(4.0, abs=TOL)


def test_perimeter_of_a_triangle():
    f, ids = build()
    poly = f.call("pg_points", {"points": [ids["A"], ids["B"], ids["C"]]})
    per = f.call("ms_perimeter", {"obj": poly.id})
    assert per.state["value"] == pytest.approx(12.0, abs=TOL)


def test_angle_between_three_points():
    f, ids = build()
    angle = f.call("ms_angle", {"a": ids["B"], "b": ids["A"], "c": ids["C"]})
    assert angle.state["value"] == pytest.approx(90.0, abs=1e-9)


def test_angle_between_two_lines():
    f, ids = build()
    ab = f.call("ln_two_points", {"a": ids["A"], "b": ids["B"]})
    ac = f.call("ln_two_points", {"a": ids["A"], "b": ids["C"]})
    angle = f.call("ms_angle_lines", {"l1": ab.id, "l2": ac.id})
    assert angle.state["value"] == pytest.approx(90.0, abs=1e-9)


def test_arc_measure():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    arc = f.call("arc_center_angles", {"center": c, "r": 1, "start": 0, "end": 90})
    measure = f.call("ms_arc_measure", {"arc": arc.id})
    assert measure.state["value"] == pytest.approx(90.0, abs=1e-9)


def test_area_of_a_triangle():
    f, ids = build()
    poly = f.call("pg_points", {"points": [ids["A"], ids["B"], ids["C"]]})
    area = f.call("ms_area", {"obj": poly.id})
    assert area.state["value"] == pytest.approx(6.0, abs=TOL)


def test_signed_area_changes_sign_with_orientation():
    f, ids = build()
    p1 = f.call("pg_points", {"points": [ids["A"], ids["B"], ids["C"]]})
    p2 = f.call("pg_points", {"points": [ids["A"], ids["C"], ids["B"]]})
    a1 = f.call("ms_signed_area", {"obj": p1.id}).state["value"]
    a2 = f.call("ms_signed_area", {"obj": p2.id}).state["value"]
    assert a1 == pytest.approx(-a2, abs=TOL)


def test_sector_area():
    f = Figure()
    area = f.call("ms_sector_area", {"r": 2.0, "angle": 90.0})
    assert area.state["value"] == pytest.approx(math.pi, abs=1e-9)


def test_radius_and_diameter():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    assert f.call("ms_radius", {"circle": circle}).state["value"] == pytest.approx(3.0, abs=TOL)
    assert f.call("ms_diameter", {"circle": circle}).state["value"] == pytest.approx(6.0, abs=TOL)


def test_circumference():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    assert f.call("ms_circumference", {"circle": circle}).state["value"] == pytest.approx(
        6 * math.pi, abs=1e-9
    )


def test_ratio_of_two_lengths():
    f, ids = build()
    r = f.call("ms_ratio", {"a": ids["A"], "b": ids["B"], "c": ids["A"], "d": ids["C"]})
    assert r.state["value"] == pytest.approx(4.0 / 3.0, abs=TOL)


def test_cross_ratio():
    """(A, B; C, D) for four collinear points at 0, 1, 2, 4 on the x-axis."""
    f = Figure()
    ids = []
    for x in (0.0, 1.0, 2.0, 4.0):
        ids.append(f.call("pt_free", {"x": x, "y": 0.0}).id)
    cr = f.call(
        "ms_cross_ratio",
        {"a": ids[0], "b": ids[1], "c": ids[2], "d": ids[3]},
    )
    # (AC/BC) / (AD/BD) = (2/1) / (4/3) = 1.5
    assert cr.state["value"] == pytest.approx(1.5, abs=1e-9)


def test_slope():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 2.0, "y": 4.0}).id
    line = f.call("ln_two_points", {"a": a, "b": b})
    assert f.call("ms_slope", {"line": line.id}).state["value"] == pytest.approx(2.0, abs=TOL)


def test_coordinates():
    f, ids = build()
    coords = f.call("ms_coordinates", {"p": ids["B"]})
    assert coords.state["x"] == pytest.approx(4.0, abs=TOL)
    assert coords.state["y"] == pytest.approx(0.0, abs=TOL)


def test_polar_coordinates():
    f = Figure()
    p = f.call("pt_free", {"x": 3.0, "y": 4.0}).id
    polar = f.call("ms_polar", {"p": p})
    assert polar.state["r"] == pytest.approx(5.0, abs=TOL)
    assert polar.state["angle"] == pytest.approx(math.degrees(math.atan2(4, 3)), abs=1e-9)


def test_power_of_a_point():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    p = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    power = f.call("ms_power", {"p": p, "circle": circle})
    # |OP|^2 - r^2 = 25 - 9 = 16
    assert power.state["value"] == pytest.approx(16.0, abs=TOL)


def test_point_line_distance():
    f, ids = build()
    ab = f.call("ln_two_points", {"a": ids["A"], "b": ids["B"]})
    d = f.call("ms_point_line_distance", {"p": ids["C"], "line": ab.id})
    assert d.state["value"] == pytest.approx(3.0, abs=TOL)


def test_median_altitude_and_bisector_lengths():
    f, ids = build()
    # the median from A goes to the midpoint of BC, which is (2, 1.5)
    median = f.call("ms_median", {"a": ids["A"], "b": ids["B"], "c": ids["C"]})
    assert median.state["value"] == pytest.approx(math.dist((0, 0), (2, 1.5)), abs=TOL)

    # the altitude from A drops to the line BC, whose equation is 3x + 4y = 12
    altitude = f.call("ms_altitude", {"a": ids["A"], "b": ids["B"], "c": ids["C"]})
    assert altitude.state["value"] == pytest.approx(12 / 5, abs=1e-9)

    # the altitude from C drops to AB, which is the x-axis
    altitude_c = f.call("ms_altitude", {"a": ids["C"], "b": ids["A"], "c": ids["B"]})
    assert altitude_c.state["value"] == pytest.approx(3.0, abs=TOL)

    # the bisector from A meets BC at the point dividing it in the ratio 4:3
    bisector = f.call("ms_bisector", {"a": ids["A"], "b": ids["B"], "c": ids["C"]})
    assert bisector.state["value"] == pytest.approx(12 * math.sqrt(2) / 7, abs=1e-9)


def test_distance_from_a_point_to_a_circle():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    p = f.call("pt_free", {"x": 10.0, "y": 0.0}).id
    d = f.call("ms_distance_point_circle", {"p": p, "circle": circle})
    assert d.state["value"] == pytest.approx(7.0, abs=TOL)


def test_segment_area_of_a_circle():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    a = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 0.0, "y": 3.0}).id
    seg = f.call("ms_segment_area", {"circle": circle, "a": a, "b": b})
    # a quarter circle of radius 3 minus the right triangle
    assert seg.state["value"] == pytest.approx(9 * math.pi / 4 - 4.5, abs=1e-9)


def test_measurement_of_a_non_point_raises():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    line = f.call("ln_two_points", {"a": a, "b": b})
    with pytest.raises(DegenerateError):
        f.call("ms_distance", {"a": a, "b": line.id})


def test_every_measurement_reports_its_kind_and_value():
    f, ids = build()
    m = f.call("ms_distance", {"a": ids["A"], "b": ids["B"]})
    assert m.kind == "measurement"
    assert set(m.state) >= {"value", "kind"}
