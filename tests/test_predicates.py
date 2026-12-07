"""Tests for the predicate operations.

A predicate reports whether a relation holds, together with the margin — how
far from the truth it is — so a caller can tell "exactly true" from "nearly
true" from "false".
"""


import pytest

from geometer_mcp.core import Figure


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def build():
    """A labelled 3-4-5 right triangle."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    for obj, name in ((a, "A"), (b, "B"), (c, "C")):
        f.set_label(obj.id, name)
    return f, {"A": a.id, "B": b.id, "C": c.id}


def test_collinear():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    c = f.call("pt_free", {"x": 2.0, "y": 2.0}).id
    d = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    assert f.call("pr_collinear", {"a": a, "b": b, "c": c}).state["holds"] is True
    assert f.call("pr_collinear", {"a": a, "b": b, "c": d}).state["holds"] is False


def test_collinear_margin_reports_the_distance():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.5, "y": 0.25}).id
    result = f.call("pr_collinear", {"a": a, "b": b, "c": c}).state
    assert result["holds"] is False
    # the margin is the (negative) distance from c to the line ab
    assert result["margin"] == pytest.approx(-0.25, abs=1e-9)


def test_concyclic():
    f = Figure()
    ids = [
        f.call("pt_free", {"x": x, "y": y}).id
        for x, y in ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))
    ]
    assert f.call("pr_concyclic", {"a": ids[0], "b": ids[1], "c": ids[2], "d": ids[3]}).state[
        "holds"
    ] is True

    off = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    assert f.call("pr_concyclic", {"a": ids[0], "b": ids[1], "c": ids[2], "d": off}).state[
        "holds"
    ] is False


def test_parallel_and_perpendicular():
    f, ids = build()
    ab = f.call("ln_two_points", {"a": ids["A"], "b": ids["B"]})
    ac = f.call("ln_two_points", {"a": ids["A"], "b": ids["C"]})
    bc = f.call("ln_two_points", {"a": ids["B"], "b": ids["C"]})
    assert f.call("pr_parallel", {"l1": ab.id, "l2": ab.id}).state["holds"] is True
    assert f.call("pr_parallel", {"l1": ab.id, "l2": ac.id}).state["holds"] is False
    assert f.call("pr_perpendicular", {"l1": ab.id, "l2": ac.id}).state["holds"] is True
    assert f.call("pr_perpendicular", {"l1": ab.id, "l2": bc.id}).state["holds"] is False


def test_equal_length():
    f, ids = build()
    d = f.call("pt_free", {"x": 0.0, "y": 4.0}).id
    result = f.call("pr_equal_length", {"a": ids["A"], "b": ids["B"], "c": ids["A"], "d": d})
    assert result.state["holds"] is True
    assert result.state["margin"] == pytest.approx(0.0, abs=1e-9)


def test_equal_angle():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    d = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    e = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    g = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    result = f.call(
        "pr_equal_angle",
        {"a": a, "b": b, "c": c, "a2": d, "b2": e, "c2": g},
    )
    assert result.state["holds"] is True


def test_midpoint_predicate():
    f, ids = build()
    m = f.call("pt_midpoint", {"a": ids["A"], "b": ids["B"]})
    assert f.call("pr_midpoint", {"m": m.id, "a": ids["A"], "b": ids["B"]}).state["holds"] is True
    assert f.call("pr_midpoint", {"m": ids["C"], "a": ids["A"], "b": ids["B"]}).state["holds"] is False


def test_on_predicate():
    f, ids = build()
    ab = f.call("ln_two_points", {"a": ids["A"], "b": ids["B"]})
    v = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": ids["A"], "through": v}).id
    assert f.call("pr_on", {"p": ids["A"], "obj": ab.id}).state["holds"] is True
    assert f.call("pr_on", {"p": ids["C"], "obj": ab.id}).state["holds"] is False
    assert f.call("pr_on", {"p": v, "obj": circle}).state["holds"] is True


def test_tangent_predicate():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    tang = f.call("ln_tangent_at", {"point": v, "circle": circle})
    assert f.call("pr_tangent", {"line": tang.id, "circle": circle}).state["holds"] is True
    secant = f.call("ln_two_points", {"a": c, "b": v})
    assert f.call("pr_tangent", {"line": secant.id, "circle": circle}).state["holds"] is False


def test_concurrent_predicate():
    f, ids = build()
    # the three medians concur at the centroid
    mid_bc = f.call("pt_midpoint", {"a": ids["B"], "b": ids["C"]})
    mid_ca = f.call("pt_midpoint", {"a": ids["C"], "b": ids["A"]})
    mid_ab = f.call("pt_midpoint", {"a": ids["A"], "b": ids["B"]})
    l1 = f.call("ln_two_points", {"a": ids["A"], "b": mid_bc.id})
    l2 = f.call("ln_two_points", {"a": ids["B"], "b": mid_ca.id})
    l3 = f.call("ln_two_points", {"a": ids["C"], "b": mid_ab.id})
    assert f.call("pr_concurrent", {"l1": l1.id, "l2": l2.id, "l3": l3.id}).state["holds"] is True

    # two altitudes and a median are not generally concurrent
    l4 = f.call("ln_two_points", {"a": ids["A"], "b": ids["B"]})
    l5 = f.call("ln_two_points", {"a": ids["B"], "b": ids["C"]})
    l6 = f.call("ln_two_points", {"a": ids["C"], "b": ids["A"]})
    assert f.call("pr_concurrent", {"l1": l4.id, "l2": l5.id, "l3": l6.id}).state["holds"] is False


def test_similar_predicate():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 4.0}).id
    d = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    e = f.call("pt_free", {"x": 6.0, "y": 0.0}).id
    g = f.call("pt_free", {"x": 0.0, "y": 8.0}).id
    result = f.call("pr_similar", {"a": a, "b": b, "c": c, "a2": d, "b2": e, "c2": g})
    assert result.state["holds"] is True
    assert result.state["margin"] == pytest.approx(0.0, abs=1e-9)


def test_similar_predicate_is_false_for_different_shapes():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 4.0}).id
    d = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    e = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    g = f.call("pt_free", {"x": 0.0, "y": 9.0}).id
    assert f.call("pr_similar", {"a": a, "b": b, "c": c, "a2": d, "b2": e, "c2": g}).state[
        "holds"
    ] is False


def test_congruent_predicate():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 4.0}).id
    d = f.call("pt_free", {"x": 10.0, "y": 0.0}).id
    e = f.call("pt_free", {"x": 13.0, "y": 0.0}).id
    g = f.call("pt_free", {"x": 10.0, "y": 4.0}).id
    assert f.call("pr_congruent", {"a": a, "b": b, "c": c, "a2": d, "b2": e, "c2": g}).state[
        "holds"
    ] is True


def test_conic_predicate():
    f = Figure()
    ids = [
        f.call("pt_free", {"x": x, "y": y}).id
        for x, y in ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))
    ]
    assert f.call("pr_conic", {"a": ids[0], "b": ids[1], "c": ids[2], "d": ids[3]}).state[
        "holds"
    ] is True


def test_harmonic_predicate():
    """A, B, C, D are harmonic when (A, B; C, D) = -1."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    d = f.call("pt_free", {"x": 1.5, "y": 0.0}).id
    assert f.call("pr_harmonic", {"a": a, "b": b, "c": c, "d": d}).state["holds"] is True
    e = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    assert f.call("pr_harmonic", {"a": a, "b": b, "c": c, "d": e}).state["holds"] is False


def test_between_and_inside_predicates():
    f, ids = build()
    mid = f.call("pt_midpoint", {"a": ids["A"], "b": ids["B"]})
    assert f.call("pr_between", {"p": mid.id, "a": ids["A"], "b": ids["B"]}).state["holds"] is True
    assert f.call("pr_between", {"p": ids["C"], "a": ids["A"], "b": ids["B"]}).state["holds"] is False


def test_inside_predicate():
    f = Figure()
    ids = [
        f.call("pt_free", {"x": x, "y": y}).id
        for x, y in ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))
    ]
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    assert f.call("pr_inside", {"p": centre, "poly": ids}).state["holds"] is True
    outside = f.call("pt_free", {"x": 5.0, "y": 5.0}).id
    assert f.call("pr_inside", {"p": outside, "poly": ids}).state["holds"] is False


def test_a_predicate_always_reports_a_margin():
    f, ids = build()
    m = f.call("pt_midpoint", {"a": ids["A"], "b": ids["B"]})
    result = f.call("pr_midpoint", {"m": m.id, "a": ids["A"], "b": ids["B"]}).state
    assert "holds" in result
    assert "margin" in result
    assert result["margin"] >= -1e-9
