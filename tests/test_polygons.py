"""Tests for the polygon and triangle operations."""

import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError


def point(f, x, y):
    return f.call("pt_free", {"x": float(x), "y": float(y)})


def state(f, obj):
    return f.objs[obj.id].state


def xy(f, obj):
    s = state(f, obj)
    return (s["x"], s["y"])


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def dot(u, v):
    return u[0] * v[0] + u[1] * v[1]


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def line_deviation(p, a, b):
    return abs(cross(sub(b, a), sub(p, a))) / dist(a, b)


def triangle_345():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 4.0, 0.0)
    c = point(f, 0.0, 3.0)
    return f, a, b, c


def shoelace(pts):
    total = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        total += p[0] * q[1] - q[0] * p[1]
    return abs(total) / 2.0


def test_pg_regular_pentagon_has_the_expected_area():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    vertex = point(f, 1.0, 0.0)
    g = f.call("pg_regular", {"center": centre, "vertex": vertex, "n": 5})
    pts = state(f, g)["pts"]

    side = dist(pts[0], pts[1])
    # area of a regular n-gon in terms of its side: (n/4) s^2 cot(pi/n)
    expected = 1.25 * side * side / math.tan(math.pi / 5)
    assert shoelace(pts) == pytest.approx(expected, rel=1e-12)


def test_pg_medial_vertices_are_the_side_midpoints():
    f, a, b, c = triangle_345()
    g = f.call("pg_medial", {"a": a, "b": b, "c": c})
    pts = state(f, g)["pts"]

    expected = {(2.0, 1.5), (0.0, 1.5), (2.0, 0.0)}
    assert len(pts) == 3
    for p in pts:
        assert min(dist(p, e) for e in expected) < 1e-12


def test_pg_orthic_points_are_the_altitude_feet():
    f = Figure()
    a = point(f, 0.0, 4.0)
    b = point(f, -3.0, 0.0)
    c = point(f, 3.0, 0.0)
    g = f.call("pg_orthic", {"a": a, "b": b, "c": c})
    pts = state(f, g)["pts"]

    vertices = [xy(f, a), xy(f, b), xy(f, c)]
    for i, foot in enumerate(pts):
        vertex = vertices[i]
        side_a, side_b = vertices[(i + 1) % 3], vertices[(i + 2) % 3]
        assert line_deviation(foot, side_a, side_b) < 1e-9
        direction = sub(side_b, side_a)
        assert dot(sub(vertex, foot), direction) == pytest.approx(0.0, abs=1e-9)


def test_pg_intouch_points_touch_the_incircle():
    f, a, b, c = triangle_345()
    g = f.call("pg_intouch", {"a": a, "b": b, "c": c})
    pts = state(f, g)["pts"]

    expected = [(1.6, 1.8), (0.0, 1.0), (1.0, 0.0)]
    for got, want in zip(pts, expected):
        assert dist(got, want) < 1e-12


def test_pg_excentral_points_are_equidistant_from_the_sides():
    f, a, b, c = triangle_345()
    g = f.call("pg_excentral", {"a": a, "b": b, "c": c})
    pts = state(f, g)["pts"]
    va, vb, vc = xy(f, a), xy(f, b), xy(f, c)
    sides = [(vb, vc), (vc, va), (va, vb)]

    assert len(pts) == 3
    for p in pts:
        distances = [line_deviation(p, u, v) for u, v in sides]
        assert max(distances) - min(distances) < 1e-9
        assert min(distances) > 0.5


def test_pg_pedal_points_are_the_perpendicular_feet():
    f, a, b, c = triangle_345()
    p = point(f, 1.0, 1.0)
    g = f.call("pg_pedal", {"p": p, "a": a, "b": b, "c": c})
    pts = state(f, g)["pts"]

    vertices = [xy(f, a), xy(f, b), xy(f, c)]
    here = xy(f, p)
    for i, foot in enumerate(pts):
        side_a, side_b = vertices[(i + 1) % 3], vertices[(i + 2) % 3]
        assert line_deviation(foot, side_a, side_b) < 1e-9
        assert dot(sub(here, foot), sub(side_b, side_a)) == pytest.approx(0.0, abs=1e-9)


def test_pg_complementary_vertices_are_midpoints_from_the_centroid():
    f, a, b, c = triangle_345()
    g = f.call("pg_complementary", {"a": a, "b": b, "c": c})
    pts = state(f, g)["pts"]
    centroid = (4.0 / 3.0, 1.0)
    expected = [
        (centroid[0] / 2.0, centroid[1] / 2.0),
        ((centroid[0] + 4.0) / 2.0, (centroid[1] + 0.0) / 2.0),
        (centroid[0] / 2.0, (centroid[1] + 3.0) / 2.0),
    ]
    for got, want in zip(pts, expected):
        assert dist(got, want) < 1e-12


def test_pg_convex_hull_drops_interior_points():
    f = Figure()
    raw = [(0, 0), (4, 0), (4, 3), (0, 3), (2, 1), (1, 2), (3, 1)]
    ids = [point(f, x, y) for x, y in raw]
    g = f.call("pg_convex_hull", {"points": ids})
    hull = state(f, g)["pts"]

    assert len(hull) == 4
    assert {tuple(round(c, 9) for c in p) for p in hull} == {
        (0.0, 0.0),
        (4.0, 0.0),
        (4.0, 3.0),
        (0.0, 3.0),
    }


def test_pg_convex_hull_rejects_collinear_input():
    f = Figure()
    ids = [point(f, x, 2 * x) for x in (0, 1, 2, 3)]
    with pytest.raises(DegenerateError):
        f.call("pg_convex_hull", {"points": ids})
