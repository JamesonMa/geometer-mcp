"""Tests for the locus family."""

import math

import pytest

from geometer_mcp.core import Figure


def point(f, x, y):
    return f.call("pt_free", {"x": float(x), "y": float(y)})


def state(f, obj):
    return f.objs[obj.id].state


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def midpoint_construction():
    f = Figure()
    a = point(f, 0.0, 0.0)
    start = point(f, 0.0, 0.0)
    end = point(f, 2.0, 0.0)
    line = f.call("ln_two_points", {"a": start, "b": end})
    sliding = f.call("pt_on_line", {"line": line, "t": 1.0})
    m = f.call("pt_midpoint", {"a": a, "b": sliding})
    return f, m, sliding


def test_locus_of_a_midpoint_is_a_segment():
    f, m, sliding = midpoint_construction()
    locus = f.call(
        "lo_locus_point",
        {"trace": m, "parameter": sliding, "lo": 0.0, "hi": 1.0, "samples": 20},
    )
    pts = state(f, locus)["pts"]

    assert len(pts) == 21
    assert all(abs(p[1]) < 1e-12 for p in pts)
    assert min(p[0] for p in pts) == pytest.approx(0.0, abs=1e-9)
    assert max(p[0] for p in pts) == pytest.approx(1.0, abs=1e-9)


def test_locus_is_pure():
    f, m, sliding = midpoint_construction()
    before = f.to_json()

    def existing(data):
        return [
            entry for entry in data["objects"] if not entry.get("op", "").startswith("lo_")
        ]

    f.call(
        "lo_locus_point",
        {"trace": m, "parameter": sliding, "lo": 0.0, "hi": 1.0, "samples": 10},
    )
    after = f.to_json()
    assert existing(after) == before["objects"]
    assert after["metadata"]["counters"].get("l") == before["metadata"]["counters"]["l"]
    assert after["metadata"]["counters"].get("p") == before["metadata"]["counters"]["p"]


def test_locus_line_traces_its_anchor():
    f = Figure()
    start = point(f, 0.0, 0.0)
    end = point(f, 4.0, 0.0)
    guide = f.call("ln_two_points", {"a": start, "b": end})
    sliding = f.call("pt_on_line", {"line": guide, "t": 0.5})
    fixed = point(f, 0.0, 3.0)
    moving = f.call("ln_two_points", {"a": sliding, "b": fixed})
    locus = f.call(
        "lo_locus_line",
        {"trace": moving, "parameter": sliding, "lo": 0.0, "hi": 1.0, "samples": 10},
    )
    pts = state(f, locus)["pts"]
    assert min(p[0] for p in pts) == pytest.approx(0.0, abs=1e-9)
    assert max(p[0] for p in pts) == pytest.approx(4.0, abs=1e-9)


def test_envelope_of_a_pencil_of_lines_is_the_common_point():
    f = Figure()
    base = point(f, 0.0, 0.0)
    far = point(f, 4.0, 0.0)
    guide = f.call("ln_two_points", {"a": base, "b": far})
    sliding = f.call("pt_on_line", {"line": guide, "t": 1.0})
    common = point(f, 0.0, 5.0)
    moving = f.call("ln_two_points", {"a": common, "b": sliding})
    envelope = f.call(
        "lo_envelope",
        {"line": moving, "parameter": sliding, "lo": 0.0, "hi": 1.0, "samples": 8},
    )
    pts = state(f, envelope)["pts"]
    assert len(pts) > 0
    for p in pts:
        assert dist(p, (0.0, 5.0)) < 1e-7


def test_function_graph_is_a_polyline():
    f = Figure()
    graph = f.call(
        "lo_function_graph",
        {"coefficients": [0.0, 1.0], "lo": 0.0, "hi": 1.0, "samples": 10},
    )
    pts = state(f, graph)["pts"]
    assert len(pts) == 11
    for x, y in pts:
        assert y == pytest.approx(x, abs=1e-12)
    assert dist(pts[0], (0.0, 0.0)) < 1e-12
    assert dist(pts[-1], (1.0, 1.0)) < 1e-12


def test_parametric_curve_is_a_polyline():
    f = Figure()
    curve = f.call(
        "lo_parametric",
        {
            "x_coefficients": [0.0, 1.0],
            "y_coefficients": [1.0, 0.0],
            "lo": 0.0,
            "hi": 1.0,
            "samples": 10,
        },
    )
    pts = state(f, curve)["pts"]
    assert len(pts) == 11
    for x, y in pts:
        assert y == pytest.approx(1.0, abs=1e-12)
    assert pts[-1][0] == pytest.approx(1.0, abs=1e-12)
