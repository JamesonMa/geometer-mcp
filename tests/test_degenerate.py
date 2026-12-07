"""Degenerate and hostile inputs.

A scratchpad is fed by a model that will occasionally construct nonsense. The
server must fail loudly and specifically, never return NaN, and never leave the
figure in a broken state.
"""

import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import (
    DegenerateError,
    DuplicateLabelError,
    UnknownObjectError,
    UnknownOpError,
)


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def test_coincident_points_define_no_line():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    with pytest.raises(DegenerateError):
        f.call("ln_two_points", {"a": a, "b": b})


def test_zero_radius_circle_is_rejected():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    with pytest.raises(DegenerateError):
        f.call("ci_center_point", {"center": c, "through": v})


def test_unknown_object_reference_raises():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    with pytest.raises(UnknownObjectError):
        f.call("pt_midpoint", {"a": a, "b": "nope"})


def test_unknown_operation_raises():
    f = Figure()
    with pytest.raises(UnknownOpError):
        f.call("pt_nonexistent", {})


def test_duplicate_label_raises():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    f.set_label(a, "P")
    with pytest.raises(DuplicateLabelError):
        f.set_label(b, "P")


def test_a_failed_construction_leaves_the_figure_usable():
    """A degenerate call must not corrupt the figure."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 2.0, "y": 0.0}).id

    with pytest.raises(DegenerateError):
        f.call("pt_circumcenter", {"a": a, "b": b, "c": c})

    # the figure still works afterwards
    mid = f.call("pt_midpoint", {"a": a, "b": b})
    assert xy(f, mid.id) == pytest.approx((2.0, 0.0), abs=1e-9)
    assert len(f.objs) == 4  # the three points and the midpoint


def test_no_state_ever_contains_nan():
    """Sweep a wide range of configurations and check that no computed state
    is NaN or infinite — a degenerate case must raise, never return NaN."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    f.call("ci_through3", {"a": a, "b": b, "c": c})
    f.call("ln_two_points", {"a": a, "b": b})

    for x, y in (
        (0.0, 0.0),
        (1.0, 0.0),
        (0.0, 1.0),
        (1.0, 1.0),
        (0.5, 0.5),
        (-1.0, -1.0),
        (1e-9, 1e-9),
    ):
        try:
            f.set_params(c, {"x": x, "y": y})
        except DegenerateError:
            pass  # a clean refusal is the correct behaviour
        for obj in f.objs.values():
            _all_finite(obj.state)


def test_a_point_sitting_on_another_point_is_handled():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    c = f.call("pt_free", {"x": 3.0, "y": 1.0}).id
    # the circumcircle of a duplicated point is undefined
    with pytest.raises(DegenerateError):
        f.call("pt_circumcenter", {"a": a, "b": b, "c": c})


def test_deleting_a_point_cascades_and_leaves_no_dangling_refs():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    mid = f.call("pt_midpoint", {"a": a, "b": b}).id
    circ = f.call("ci_center_point", {"center": a, "through": b}).id

    f.delete(a)
    assert a not in f.objs
    assert mid not in f.objs
    assert circ not in f.objs
    # every remaining object still computes
    f.compute()


def test_deleting_a_middle_object_keeps_the_rest_consistent():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 3.0}).id
    mid = f.call("pt_midpoint", {"a": a, "b": b}).id
    circ = f.call("pt_circumcenter", {"a": a, "b": b, "c": c}).id

    f.delete(mid)
    assert mid not in f.objs
    assert circ in f.objs
    f.compute()


def test_intersection_branch_out_of_range_raises():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    a = f.call("pt_free", {"x": -5.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    line = f.call("ln_two_points", {"a": a, "b": b}).id
    with pytest.raises(DegenerateError):
        f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 7})


def test_negative_branch_raises():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    a = f.call("pt_free", {"x": -5.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    line = f.call("ln_two_points", {"a": a, "b": b}).id
    with pytest.raises(DegenerateError):
        f.call("ix_line_circle", {"line": line, "circle": circle, "branch": -1})


def test_ratio_of_one_for_apollonius_is_degenerate():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    with pytest.raises(DegenerateError):
        f.call("ci_apollonius", {"a": a, "b": b, "ratio": 1})


def test_negative_ratio_is_rejected():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    with pytest.raises(DegenerateError):
        f.call("ci_apollonius", {"a": a, "b": b, "ratio": -2})


def test_external_division_with_ratio_one_is_at_infinity():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    with pytest.raises(DegenerateError):
        f.call("pt_division", {"a": a, "b": b, "ratio": 1, "internal": False})


def test_concentric_circles_have_no_radical_axis():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    k1 = f.call("ci_center_point", {"center": c, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c, "through": v2}).id
    with pytest.raises(DegenerateError):
        f.call("ln_radical_axis", {"c1": k1, "c2": k2})


def test_concentric_circles_do_not_intersect():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    k1 = f.call("ci_center_point", {"center": c, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c, "through": v2}).id
    with pytest.raises(DegenerateError):
        f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 0})


def test_a_figure_with_no_objects_serialises():
    f = Figure()
    data = f.to_json()
    assert data["objects"] == []
    g = Figure.from_json(data)
    assert g.objs == {}


def _all_finite(state):
    for value in state.values():
        if isinstance(value, (int, float)):
            assert math.isfinite(value), f"non-finite {value} in {state}"
        elif isinstance(value, tuple):
            assert all(math.isfinite(v) for v in value)


def test_very_large_coordinates_stay_finite():
    f = Figure()
    a = f.call("pt_free", {"x": 1e8, "y": 1e8}).id
    b = f.call("pt_free", {"x": 1e8 + 1, "y": 1e8}).id
    c = f.call("pt_free", {"x": 1e8, "y": 1e8 + 1}).id
    circ = f.call("ci_through3", {"a": a, "b": b, "c": c})
    _all_finite(f.objs[circ.id].state)


def test_very_small_coordinates_do_not_underflow_to_crash():
    """A triangle with side 1e-8 is legitimate: degeneracy must be relative."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1e-8, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 1e-8}).id
    circ = f.call("ci_through3", {"a": a, "b": b, "c": c})
    st = f.objs[circ.id].state
    _all_finite(st)
    # the circumradius of this right triangle is half the hypotenuse
    assert st["r"] == pytest.approx(1e-8 / 2 * math.sqrt(2), rel=1e-6)
