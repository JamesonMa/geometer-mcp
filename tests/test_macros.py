"""Tests for user-defined macros (custom tools)."""

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError, UnknownObjectError, UnknownOpError


def point(f, x, y):
    return f.call("pt_free", {"x": float(x), "y": float(y)})


MIDPOINT_TRIANGLE_CIRCLE = [
    {"op": "pt_midpoint", "args": {"a": "$A", "b": "$B"}},
    {"op": "pt_midpoint", "args": {"a": "$B", "b": "$C"}},
    {"op": "pt_midpoint", "args": {"a": "$C", "b": "$A"}},
    {"op": "ci_through3", "args": {"a": "@0", "b": "@1", "c": "@2"}},
]


def test_the_same_macro_applied_twice_creates_distinct_objects():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 4.0, 0.0)
    c = point(f, 0.0, 3.0)
    d = point(f, 10.0, 10.0)
    e = point(f, 14.0, 10.0)
    g = point(f, 10.0, 13.0)

    f.call("mc_define", {"name": "midcircle", "steps": MIDPOINT_TRIANGLE_CIRCLE})
    first = f.call(
        "mc_apply",
        {"name": "midcircle", "bindings": {"A": a.id, "B": b.id, "C": c.id}},
    )
    second = f.call(
        "mc_apply",
        {"name": "midcircle", "bindings": {"A": d.id, "B": e.id, "C": g.id}},
    )

    assert len(first) == 4
    assert len(second) == 4
    assert set(first).isdisjoint(second)
    circle = f.objs[first[3]]
    assert circle.state["r"] > 0


def test_define_recorded_the_inputs():
    f = Figure()
    f.call("mc_define", {"name": "midcircle", "steps": MIDPOINT_TRIANGLE_CIRCLE})
    listed = f.call("mc_list", {})
    assert [entry["name"] for entry in listed] == ["midcircle"]
    assert listed[0]["inputs"] == ["A", "B", "C"]


def test_apply_an_unknown_macro_raises():
    f = Figure()
    with pytest.raises(UnknownObjectError):
        f.call("mc_apply", {"name": "nope", "bindings": {}})


def test_apply_with_a_missing_binding_raises():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 1.0, 0.0)
    point(f, 0.0, 1.0)
    f.call("mc_define", {"name": "midcircle", "steps": MIDPOINT_TRIANGLE_CIRCLE})
    with pytest.raises(DegenerateError):
        f.call("mc_apply", {"name": "midcircle", "bindings": {"A": a.id, "B": b.id}})


def test_define_rejects_an_unknown_step():
    f = Figure()
    with pytest.raises(UnknownOpError):
        f.call(
            "mc_define",
            {"name": "bad", "steps": [{"op": "no_such_op", "args": {}}]},
        )


def test_delete_removes_the_macro():
    f = Figure()
    f.call("mc_define", {"name": "midcircle", "steps": MIDPOINT_TRIANGLE_CIRCLE})
    f.call("mc_delete", {"name": "midcircle"})
    assert f.call("mc_list", {}) == []


def test_a_failed_application_leaves_no_partial_objects():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 1.0, 0.0)
    c = point(f, 0.0, 1.0)
    # the third midpoint is fine, but ci_through3 gets the same point twice
    steps = [
        {"op": "pt_midpoint", "args": {"a": "$A", "b": "$B"}},
        {"op": "ci_through3", "args": {"a": "@0", "b": "$C", "c": "$C"}},
    ]
    f.call("mc_define", {"name": "bad", "steps": steps})
    before = len(f.objs)
    with pytest.raises(DegenerateError):
        f.call("mc_apply", {"name": "bad", "bindings": {"A": a.id, "B": b.id, "C": c.id}})
    assert len(f.objs) == before
