"""The two worked examples from the spec: the pentagon theorem and the
10-14-12 similarity."""

import math
from pathlib import Path

import pytest

from geometer_mcp.drag import drag_test
from geometer_mcp.fixtures import build_pentagon, build_triangle_10_14_12
from geometer_mcp.rel import check_relation
from geometer_mcp.serialize import dumps, load

PENTAGON_RELATION = (
    "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)"
)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def xy(f, name):
    st = f.resolve(name).state
    return (st["x"], st["y"])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def test_pentagon_sides_are_equal():
    f = build_pentagon()
    pts = [xy(f, name) for name in "ABCDE"]
    sides = [dist(pts[i], pts[(i + 1) % 5]) for i in range(5)]
    assert max(sides) - min(sides) < 1e-9


def test_pentagon_relation_holds_at_the_centre():
    f = build_pentagon()
    report = check_relation(f, PENTAGON_RELATION)
    assert report["holds"] is True
    assert abs(report["residual"]) < 1e-9


def test_pentagon_drag_holds_on_the_arc():
    f = build_pentagon()
    report = drag_test(f, PENTAGON_RELATION, n=80, seed=31)
    assert report.invalid == 0
    assert report.holds == report.valid
    assert report.fails == 0


def test_pentagon_p_is_restricted_to_arc_bc():
    f = build_pentagon()
    assert f.resolve("P").params["range"] == [162.5, 233.5]


def test_triangle_has_sides_10_14_12():
    f = build_triangle_10_14_12()
    assert dist(xy(f, "A"), xy(f, "B")) == pytest.approx(10.0)
    assert dist(xy(f, "B"), xy(f, "C")) == pytest.approx(12.0)
    assert dist(xy(f, "C"), xy(f, "A")) == pytest.approx(14.0)


def test_triangle_E_is_the_bisector_foot():
    f = build_triangle_10_14_12()
    assert dist(xy(f, "E"), (5.0, 0.0)) < 1e-9


def test_triangle_D_is_the_foot_from_B_to_AE():
    f = build_triangle_10_14_12()
    a, e, b, d = (xy(f, name) for name in ("A", "E", "B", "D"))
    ae = (e[0] - a[0], e[1] - a[1])
    bd = (d[0] - b[0], d[1] - b[1])
    assert ae[0] * bd[0] + ae[1] * bd[1] == pytest.approx(0.0, abs=1e-9)
    # D lies on AE
    cross = ae[0] * (d[1] - a[1]) - ae[1] * (d[0] - a[0])
    assert abs(cross) / math.hypot(*ae) < 1e-9


def test_triangle_ES_is_five_thirds():
    f = build_triangle_10_14_12()
    report = check_relation(f, "dist(E, S) == 5/3")
    assert report["holds"] is True
    assert abs(report["residual"]) < 1e-9


def test_triangle_similarity_is_detected():
    f = build_triangle_10_14_12()
    m, s, e, a, b = (f.resolve(name) for name in ("M", "S", "E", "A", "B"))
    predicate = f.call(
        "pr_similar",
        {"a": m, "b": s, "c": e, "a2": m, "b2": a, "c2": b},
    )
    assert predicate.state["holds"] is True
    report = check_relation(f, "similar(M, S, E, M, A, B)")
    assert report["holds"] is True


def test_example_files_match_the_builders():
    pentagon = load(EXAMPLES / "fig_pentagon.json")
    triangle = load(EXAMPLES / "fig_triangle.json")
    assert dumps(pentagon) == dumps(build_pentagon())
    assert dumps(triangle) == dumps(build_triangle_10_14_12())
