"""Tests for the six transforms."""

import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.drag import drag_test
from geometer_mcp.errors import NotSupportedError


def point(f, x, y):
    return f.call("pt_free", {"x": float(x), "y": float(y)})


def state(f, obj):
    return f.objs[obj.id].state


def xy(f, obj):
    s = state(f, obj)
    return (s["x"], s["y"])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def test_reflect_a_point_across_a_line():
    f = Figure()
    a = point(f, 1.0, 2.0)
    m1 = point(f, 0.0, -1.0)
    m2 = point(f, 0.0, 1.0)
    mirror = f.call("ln_two_points", {"a": m1, "b": m2})
    image = f.call("tf_reflect", {"obj": a, "mirror": mirror})
    assert dist(xy(f, image), (-1.0, 2.0)) < 1e-12


def test_reflect_a_point_across_a_point():
    f = Figure()
    a = point(f, 1.0, 2.0)
    centre = point(f, 0.0, 0.0)
    image = f.call("tf_reflect", {"obj": a, "mirror": centre})
    assert dist(xy(f, image), (-1.0, -2.0)) < 1e-12


def test_rotate_a_point_by_ninety_degrees():
    f = Figure()
    a = point(f, 1.0, 0.0)
    centre = point(f, 0.0, 0.0)
    image = f.call("tf_rotate", {"obj": a, "center": centre, "angle": 90.0})
    assert dist(xy(f, image), (0.0, 1.0)) < 1e-12


def test_translate_a_segment():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 2.0, 1.0)
    seg = f.call("seg_two_points", {"a": a, "b": b})
    origin = point(f, 0.0, 0.0)
    target = point(f, 3.0, 4.0)
    image = f.call("tf_translate", {"obj": seg, "from": origin, "to": target})
    st = state(f, image)
    assert dist(st["a"], (3.0, 4.0)) < 1e-12
    assert dist(st["b"], (5.0, 5.0)) < 1e-12


def test_scale_doubles_a_segment_length():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 2.0, 1.0)
    seg = f.call("seg_two_points", {"a": a, "b": b})
    centre = point(f, 0.0, 0.0)
    image = f.call("tf_scale", {"obj": seg, "center": centre, "ratio": 2.0})
    st = state(f, image)
    assert dist(st["a"], st["b"]) == pytest.approx(2.0 * math.hypot(2.0, 1.0))


def test_spiral_rotates_and_scales():
    f = Figure()
    a = point(f, 1.0, 0.0)
    centre = point(f, 0.0, 0.0)
    image = f.call("tf_spiral", {"obj": a, "center": centre, "angle": 90.0, "ratio": 2.0})
    assert dist(xy(f, image), (0.0, 2.0)) < 1e-12


def test_invert_a_point_in_a_unit_circle():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    through = point(f, 1.0, 0.0)
    circle = f.call("ci_center_point", {"center": centre, "through": through})
    p = point(f, 2.0, 0.0)
    image = f.call("tf_invert", {"obj": p, "circle": circle})
    assert dist(xy(f, image), (0.5, 0.0)) < 1e-12


def test_reflect_a_circle_keeps_its_radius():
    f = Figure()
    centre = point(f, 1.0, 2.0)
    through = point(f, 2.0, 2.0)
    circle = f.call("ci_center_point", {"center": centre, "through": through})
    m1 = point(f, 0.0, -1.0)
    m2 = point(f, 0.0, 1.0)
    mirror = f.call("ln_two_points", {"a": m1, "b": m2})
    image = f.call("tf_reflect", {"obj": circle, "mirror": mirror})
    st = state(f, image)
    assert dist(st["center"], (-1.0, 2.0)) < 1e-12
    assert st["r"] == pytest.approx(1.0)


def test_transform_a_polygon():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 2.0, 0.0)
    c = point(f, 0.0, 1.0)
    poly = f.call("pg_points", {"points": [a, b, c]})
    centre = point(f, 0.0, 0.0)
    image = f.call("tf_rotate", {"obj": poly, "center": centre, "angle": 90.0})
    pts = state(f, image)["pts"]
    assert dist(pts[0], (0.0, 0.0)) < 1e-12
    assert dist(pts[1], (0.0, 2.0)) < 1e-12
    assert dist(pts[2], (-1.0, 0.0)) < 1e-12


def test_a_transform_follows_its_source():
    f = Figure()
    a = point(f, 1.0, 0.0)
    centre = point(f, 0.0, 0.0)
    image = f.call("tf_rotate", {"obj": a, "center": centre, "angle": 90.0})
    assert dist(xy(f, image), (0.0, 1.0)) < 1e-12
    f.set_params(a.id, {"x": 0.0, "y": 1.0})
    assert dist(xy(f, image), (-1.0, 0.0)) < 1e-12


def test_a_transform_preserves_the_kind():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 2.0, 1.0)
    seg = f.call("seg_two_points", {"a": a, "b": b})
    centre = point(f, 0.0, 0.0)
    image = f.call("tf_scale", {"obj": seg, "center": centre, "ratio": 2.0})
    assert image.kind == "segment"


def test_inversion_of_a_line_not_through_the_centre_is_unsupported():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    through = point(f, 1.0, 0.0)
    circle = f.call("ci_center_point", {"center": centre, "through": through})
    a = point(f, 2.0, -1.0)
    b = point(f, 2.0, 1.0)
    line = f.call("ln_two_points", {"a": a, "b": b})
    with pytest.raises(NotSupportedError):
        f.call("tf_invert", {"obj": line, "circle": circle})


def test_inversion_of_a_line_through_the_centre_stays_a_line():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    through = point(f, 1.0, 0.0)
    circle = f.call("ci_center_point", {"center": centre, "through": through})
    a = point(f, 1.0, 0.0)
    b = point(f, 2.0, 0.0)
    line = f.call("ln_two_points", {"a": a, "b": b})
    image = f.call("tf_invert", {"obj": line, "circle": circle})
    st = state(f, image)
    assert dist(st["a"], st["b"]) > 0
    assert st["a"][1] == pytest.approx(0.0)
    assert st["b"][1] == pytest.approx(0.0)


def test_fig_range_records_a_parameter_interval():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    through = point(f, 1.0, 0.0)
    circle = f.call("ci_center_point", {"center": centre, "through": through})
    p = f.call("pt_on_circle", {"circle": circle, "angle": 100.0})
    f.call("fig_range", {"ref": p, "lo": 80.0, "hi": 120.0})
    assert p.params["range"] == [80.0, 120.0]


def test_fig_range_constrains_a_free_point_on_both_axes():
    f = Figure()
    a = point(f, 5.0, 5.0)
    far = point(f, 0.0, 100.0)
    f.set_label(a.id, "A")
    f.call("fig_range", {"ref": a, "lo": 0.0, "hi": 10.0})
    assert a.params["range"] == {"x": [0.0, 10.0], "y": [0.0, 10.0]}

    report = drag_test(
        f,
        "x(A) >= 0 and x(A) <= 10",
        n=60,
        seed=4,
        ranges={far.id: {"x": [0.0, 0.0], "y": [100.0, 100.0]}},
    )
    assert report.fails == 0
    assert report.holds == report.valid
