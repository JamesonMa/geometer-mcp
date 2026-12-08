"""Tests for the sampled conic family."""

import math

import pytest

from geometer_mcp.core import Figure


def point(f, x, y):
    return f.call("pt_free", {"x": float(x), "y": float(y)})


def state(f, obj):
    return f.objs[obj.id].state


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def line_distance(p, a, b):
    d = (b[0] - a[0], b[1] - a[1])
    v = (p[0] - a[0], p[1] - a[1])
    return abs(d[0] * v[1] - d[1] * v[0]) / math.hypot(*d)


def test_ellipse_samples_satisfy_the_sum_of_distances():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    ellipse = f.call("cn_ellipse", {"center": centre, "a": 5.0, "b": 3.0})
    st = state(f, ellipse)

    assert len(st["foci"]) == 2
    f1, f2 = st["foci"]
    for p in st["samples"][::30]:
        assert dist(p, f1) + dist(p, f2) == pytest.approx(10.0, rel=1e-9)


def test_a_circular_ellipse_agrees_with_ix_line_circle():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    right = point(f, 1.0, 0.0)
    left = point(f, -1.0, 0.0)
    circle = f.call("ci_center_point", {"center": centre, "through": right})
    ellipse = f.call("cn_ellipse", {"center": centre, "a": 1.0, "b": 1.0})
    line = f.call("ln_two_points", {"a": left, "b": right})

    for branch in (0, 1):
        from_conic = state(
            f, f.call("ix_line_conic", {"line": line, "conic": ellipse, "branch": branch})
        )
        from_circle = state(
            f, f.call("ix_line_circle", {"line": line, "circle": circle, "branch": branch})
        )
        assert dist(
            (from_conic["x"], from_conic["y"]), (from_circle["x"], from_circle["y"])
        ) == pytest.approx(0.0, abs=1e-8)


def test_parabola_samples_are_equidistant_from_focus_and_directrix():
    f = Figure()
    focus = point(f, 0.0, 1.0)
    d1 = point(f, -1.0, -1.0)
    d2 = point(f, 1.0, -1.0)
    directrix = f.call("ln_two_points", {"a": d1, "b": d2})
    parabola = f.call("cn_parabola", {"focus": focus, "directrix": directrix})
    st = state(f, parabola)

    fh = state(f, focus)
    here = (fh["x"], fh["y"])
    sa, sb = state(f, d1), state(f, d2)
    a, b = (sa["x"], sa["y"]), (sb["x"], sb["y"])
    for p in st["samples"][::20]:
        assert dist(p, here) == pytest.approx(line_distance(p, a, b), rel=1e-9)


def test_cn_center_returns_the_centre():
    f = Figure()
    centre = point(f, 2.0, 3.0)
    ellipse = f.call("cn_ellipse", {"center": centre, "a": 5.0, "b": 3.0})
    got = state(f, f.call("cn_center", {"conic": ellipse}))
    assert dist((got["x"], got["y"]), (2.0, 3.0)) < 1e-9


def test_cn_tangent_at_a_point_on_the_ellipse():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    ellipse = f.call("cn_ellipse", {"center": centre, "a": 5.0, "b": 3.0})
    p = point(f, 5.0, 0.0)
    tangent = state(f, f.call("cn_tangent_at", {"conic": ellipse, "point": p}))
    assert tangent["a"][0] == pytest.approx(5.0, abs=1e-9)
    assert tangent["b"][0] == pytest.approx(5.0, abs=1e-9)


def test_cn_through5_reconstructs_a_circle():
    f = Figure()
    ids = []
    for i in range(5):
        angle = math.radians(72.0 * i)
        ids.append(point(f, math.cos(angle), math.sin(angle)))
    conic = f.call("cn_through5", {"points": ids})
    left = point(f, -2.0, 0.0)
    right = point(f, 2.0, 0.0)
    line = f.call("ln_two_points", {"a": left, "b": right})

    hits = []
    for branch in (0, 1):
        hit = state(f, f.call("ix_line_conic", {"line": line, "conic": conic, "branch": branch}))
        hits.append((hit["x"], hit["y"]))
    hits.sort()
    assert dist(hits[0], (-1.0, 0.0)) < 1e-7
    assert dist(hits[1], (1.0, 0.0)) < 1e-7


def test_cn_intersections_of_two_unit_circles():
    f = Figure()
    o1 = point(f, 0.0, 0.0)
    o2 = point(f, 1.0, 0.0)
    c1 = f.call("cn_ellipse", {"center": o1, "a": 1.0, "b": 1.0})
    c2 = f.call("cn_ellipse", {"center": o2, "a": 1.0, "b": 1.0})
    result = state(f, f.call("cn_intersections", {"c1": c1, "c2": c2}))
    points = sorted(result["points"])

    assert len(points) == 2
    assert dist(points[0], (0.5, -math.sqrt(3.0) / 2.0)) < 1e-6
    assert dist(points[1], (0.5, math.sqrt(3.0) / 2.0)) < 1e-6


def test_ix_conic_conic_selects_by_branch():
    f = Figure()
    o1 = point(f, 0.0, 0.0)
    o2 = point(f, 1.0, 0.0)
    c1 = f.call("cn_ellipse", {"center": o1, "a": 1.0, "b": 1.0})
    c2 = f.call("cn_ellipse", {"center": o2, "a": 1.0, "b": 1.0})
    low = state(f, f.call("ix_conic_conic", {"k1": c1, "k2": c2, "branch": 0}))
    high = state(f, f.call("ix_conic_conic", {"k1": c1, "k2": c2, "branch": 1}))
    assert (low["x"], low["y"])[1] < (high["x"], high["y"])[1]
    assert dist((low["x"], low["y"]), (0.5, -math.sqrt(3.0) / 2.0)) < 1e-6
