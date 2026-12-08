"""Tests for the classical constructions: Euler line, Simson line, Miquel
point and the spiral-similarity centre."""

import math

import pytest

from geometer_mcp import geom
from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError


def point(f, x, y):
    return f.call("pt_free", {"x": float(x), "y": float(y)})


def state(f, obj):
    return f.objs[obj.id].state


def xy(f, obj):
    s = state(f, obj)
    return (s["x"], s["y"])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def line_deviation(p, a, b):
    d = (b[0] - a[0], b[1] - a[1])
    v = (p[0] - a[0], p[1] - a[1])
    return abs(d[0] * v[1] - d[1] * v[0]) / math.hypot(*d)


def triangle_345():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 4.0, 0.0)
    c = point(f, 0.0, 3.0)
    return f, a, b, c


def test_euler_line_passes_through_centroid_and_circumcentre():
    f, a, b, c = triangle_345()
    line = state(f, f.call("cl_euler_line", {"a": a, "b": b, "c": c}))

    centroid = (4.0 / 3.0, 1.0)
    circumcentre = (2.0, 1.5)
    assert line_deviation(centroid, line["a"], line["b"]) < 1e-9
    assert line_deviation(circumcentre, line["a"], line["b"]) < 1e-9


def test_euler_line_is_undefined_for_an_equilateral_triangle():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 2.0, 0.0)
    c = point(f, 1.0, math.sqrt(3.0))
    with pytest.raises(DegenerateError):
        f.call("cl_euler_line", {"a": a, "b": b, "c": c})


def test_simson_line_contains_the_three_feet_for_a_point_on_the_circle():
    f, a, b, c = triangle_345()
    p = point(f, 2.0, 4.0)  # on the circumcircle centred (2, 1.5), radius 2.5
    line = state(f, f.call("cl_simson_line", {"p": p, "a": a, "b": b, "c": c}))

    va, vb, vc = xy(f, a), xy(f, b), xy(f, c)
    here = xy(f, p)
    feet = [
        geom.project_point(here, vb, vc),
        geom.project_point(here, vc, va),
        geom.project_point(here, va, vb),
    ]
    for foot in feet:
        assert line_deviation(foot, line["a"], line["b"]) < 1e-9


def test_simson_line_rejects_a_point_off_the_circle():
    f, a, b, c = triangle_345()
    p = point(f, 2.0, 1.0)  # inside the circumcircle
    with pytest.raises(DegenerateError):
        f.call("cl_simson_line", {"p": p, "a": a, "b": b, "c": c})


def test_miquel_point_lies_on_all_four_circles():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 4.0, 0.0)
    c = point(f, 5.0, 3.0)
    d = point(f, 1.0, 4.0)
    m = xy(f, f.call("cl_miquel_point", {"a": a, "b": b, "c": c, "d": d}))

    pa, pb, pc, pd = xy(f, a), xy(f, b), xy(f, c), xy(f, d)
    e = geom.intersect_lines(
        geom.line_through(pa, pb), geom.line_through(pc, pd)
    )
    g = geom.intersect_lines(
        geom.line_through(pb, pc), geom.line_through(pd, pa)
    )
    for triple in ((pb, pc, e), (pc, pd, g), (pd, pa, e), (pa, pb, g)):
        centre = geom.circumcenter(*triple)
        radius = dist(centre, triple[0])
        assert dist(centre, m) == pytest.approx(radius, rel=1e-9, abs=1e-9)


def test_spiral_centre_maps_one_segment_onto_another():
    f = Figure()
    a = point(f, 1.0, 0.0)
    b = point(f, 2.0, 0.0)
    a2 = point(f, 0.0, 1.0)
    b2 = point(f, 0.0, 2.0)
    o = xy(f, f.call("cl_spiral_center", {"a": a, "b": b, "a2": a2, "b2": b2}))

    assert dist(o, (0.0, 0.0)) < 1e-12


def test_spiral_centre_is_equally_scaled_and_rotated():
    f = Figure()
    a = point(f, 3.0, 1.0)
    b = point(f, -1.0, 4.0)
    a2 = point(f, 2.0, 5.0)
    b2 = point(f, -4.0, 2.0)
    o = xy(f, f.call("cl_spiral_center", {"a": a, "b": b, "a2": a2, "b2": b2}))

    # The same complex multiplier maps both endpoints.
    def complex_of(p):
        return complex(p[0], p[1])

    here = complex_of(o)
    lam_a = (complex_of(xy(f, a2)) - here) / (complex_of(xy(f, a)) - here)
    lam_b = (complex_of(xy(f, b2)) - here) / (complex_of(xy(f, b)) - here)
    assert abs(lam_a - lam_b) < 1e-9


def test_spiral_centre_rejects_a_pure_translation():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 2.0, 1.0)
    a2 = point(f, 3.0, 0.0)
    b2 = point(f, 5.0, 1.0)
    with pytest.raises(DegenerateError):
        f.call("cl_spiral_center", {"a": a, "b": b, "a2": a2, "b2": b2})
