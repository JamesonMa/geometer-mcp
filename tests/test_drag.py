"""Tests for the drag-test.

A drag-test is the engine's evidence machine: it samples every parameter
jointly, drops configurations the construction cannot complete, and reports
what survived. These tests pin the accounting, the purity guarantee, and the
picture it hands back.
"""

import json

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.drag import drag_test
from geometer_mcp.errors import UnknownObjectError

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

PENTAGON_RELATION = (
    "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)"
)


def build_pentagon(p_angle=198.0, p_lo=162.5, p_hi=233.5):
    """A regular pentagon with P restricted to the arc BC.

    The five vertices are points on one circle at pinned angles, so the polygon
    stays regular while the centre and the radius-defining point are dragged.
    """
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    vertex = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": centre, "through": vertex})
    ids = {}
    for name, angle in (("A", 90.0), ("B", 162.0), ("C", 234.0), ("D", 306.0), ("E", 18.0)):
        point = f.call(
            "pt_on_circle",
            {"circle": circle, "angle": angle, "range": [angle, angle]},
        )
        f.set_label(point.id, name)
        ids[name] = point.id
    p = f.call(
        "pt_on_circle",
        {"circle": circle, "angle": p_angle, "range": [p_lo, p_hi]},
    )
    f.set_label(p.id, "P")
    ids["P"] = p.id
    return f, ids, circle


def build_fragile_intersection(qx=(0.0, 2.0), qy=(0.0, 4.0)):
    """A line through a fixed point and a moving point, crossing a unit circle.

    Most positions meet the circle, but some lines miss it entirely; those
    samples are invalid constructions, not failed relations.
    """
    f = Figure()
    o = f.call("pt_free", {"x": 0.0, "y": 0.0})
    through = f.call("pt_free", {"x": 1.0, "y": 0.0})
    p = f.call("pt_free", {"x": 0.0, "y": 2.0})
    q = f.call("pt_free", {"x": 1.0, "y": 0.0})
    f.set_label(o.id, "O")
    f.set_label(p.id, "P")
    circle = f.call("ci_center_point", {"center": o, "through": through})
    line = f.call("ln_two_points", {"a": p, "b": q})
    f.call("ix_line_circle", {"line": line, "circle": circle})
    ranges = {
        o.id: {"x": [0.0, 0.0], "y": [0.0, 0.0]},
        through.id: {"x": [1.0, 1.0], "y": [0.0, 0.0]},
        p.id: {"x": [0.0, 0.0], "y": [2.0, 2.0]},
        q.id: {"x": list(qx), "y": list(qy)},
    }
    return f, ranges


def test_degenerate_samples_excluded():
    f, ranges = build_fragile_intersection()
    report = drag_test(f, "dist(O, P) >= 0", n=80, seed=3, ranges=ranges)

    assert report.invalid > 0
    assert report.valid > 0
    assert report.holds + report.fails == report.valid
    assert report.valid + report.invalid == report.total


def test_state_restored():
    f, _ids, _circle = build_pentagon()
    before = json.dumps(f.to_json(), sort_keys=True)
    drag_test(f, PENTAGON_RELATION, n=10, seed=4)
    after = json.dumps(f.to_json(), sort_keys=True)
    assert before == after


def test_pentagon_arc_relation_holds():
    f, _ids, _circle = build_pentagon()
    report = drag_test(f, PENTAGON_RELATION, n=60, seed=5)

    assert report.invalid == 0
    assert report.valid == report.total
    assert report.holds == report.valid
    assert report.fails == 0
    assert report.valid_fraction >= 0.5
    assert report.inconclusive is False


def test_pentagon_fails_off_arc():
    f, _ids, _circle = build_pentagon(p_lo=0.0, p_hi=360.0)
    report = drag_test(f, PENTAGON_RELATION, n=120, seed=6)

    assert report.invalid == 0
    assert report.fails > 0
    assert report.worst is not None
    assert report.worst["holds"] is False
    assert report.max_residual > 0


def test_inconclusive_when_too_fragile():
    # every line position here misses the unit circle
    f, ranges = build_fragile_intersection(qx=(3.0, 5.0))
    report = drag_test(f, "dist(O, P) >= 0", n=40, seed=7, ranges=ranges)

    # only the centre and the perturbations of the pinned axes complete; every
    # sampled position of the moving point misses the circle
    assert report.invalid > 0
    assert report.valid < report.invalid
    assert report.valid_fraction < 0.5
    assert report.inconclusive is True


def test_png_attached():
    f, _ids, _circle = build_pentagon()
    report = drag_test(f, PENTAGON_RELATION, n=10, seed=8)
    assert report.png.startswith(PNG_MAGIC)


def test_report_counts_add_up_and_carry_seed():
    f, _ids, _circle = build_pentagon(p_lo=0.0, p_hi=360.0)
    report = drag_test(f, PENTAGON_RELATION, n=25, seed=9)

    assert report.total == report.valid + report.invalid
    assert report.holds + report.fails == report.valid
    assert report.seed == 9
    assert 0.0 <= report.valid_fraction <= 1.0


def test_a_bad_expression_is_rejected_before_sampling():
    from geometer_mcp.errors import ParseError

    f, _ids, _circle = build_pentagon()
    with pytest.raises(ParseError):
        drag_test(f, "dist(P, A", n=5, seed=10)


def test_an_unknown_label_is_rejected_before_sampling():
    f, _ids, _circle = build_pentagon()
    with pytest.raises(UnknownObjectError):
        drag_test(f, "dist(P, Z) == 0", n=5, seed=11)
