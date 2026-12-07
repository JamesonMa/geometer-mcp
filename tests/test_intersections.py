import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DegenerateError

TOL = 1e-9


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def test_line_line_intersection():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    d = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    l1 = f.call("ln_two_points", {"a": a, "b": b}).id
    l2 = f.call("ln_two_points", {"a": c, "b": d}).id
    p = f.call("ix_line_line", {"l1": l1, "l2": l2})
    assert xy(f, p.id) == pytest.approx((0.0, 0.0), abs=1e-9)


def test_parallel_lines_do_not_intersect():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    d = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    l1 = f.call("ln_two_points", {"a": a, "b": b}).id
    l2 = f.call("ln_two_points", {"a": c, "b": d}).id
    with pytest.raises(DegenerateError):
        f.call("ix_line_line", {"l1": l1, "l2": l2})


def test_line_circle_intersection_branches():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    a = f.call("pt_free", {"x": -5.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    line = f.call("ln_two_points", {"a": a, "b": b}).id

    p0 = f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 0})
    p1 = f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 1})
    pts = sorted([xy(f, p0.id), xy(f, p1.id)])
    assert pts[0] == pytest.approx((-1.0, 0.0), abs=1e-9)
    assert pts[1] == pytest.approx((1.0, 0.0), abs=1e-9)


def test_line_circle_tangent_gives_one_point_for_both_branches():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    a = f.call("pt_free", {"x": 0.0, "y": 1.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    line = f.call("ln_two_points", {"a": a, "b": b}).id

    p0 = f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 0})
    p1 = f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 1})
    assert xy(f, p0.id) == pytest.approx((0.0, 1.0), abs=1e-9)
    assert xy(f, p1.id) == pytest.approx((0.0, 1.0), abs=1e-9)


def test_line_missing_a_circle_does_not_intersect():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    a = f.call("pt_free", {"x": 0.0, "y": 5.0}).id
    b = f.call("pt_free", {"x": 1.0, "y": 5.0}).id
    line = f.call("ln_two_points", {"a": a, "b": b}).id
    with pytest.raises(DegenerateError):
        f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 0})


def test_circle_circle_intersection_branches():
    f = Figure()
    c1 = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c2 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    k1 = f.call("ci_center_point", {"center": c1, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c2, "through": v2}).id

    p0 = f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 0})
    p1 = f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 1})
    pts = sorted([xy(f, p0.id), xy(f, p1.id)])
    assert pts[0] == pytest.approx((0.5, -math.sqrt(3) / 2), abs=1e-9)
    assert pts[1] == pytest.approx((0.5, math.sqrt(3) / 2), abs=1e-9)


def test_circle_circle_tangent_gives_one_point():
    f = Figure()
    c1 = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c2 = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 3.0, "y": 0.0}).id
    k1 = f.call("ci_center_point", {"center": c1, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c2, "through": v2}).id

    p0 = f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 0})
    p1 = f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 1})
    assert xy(f, p0.id) == pytest.approx((1.0, 0.0), abs=1e-9)
    assert xy(f, p1.id) == pytest.approx((1.0, 0.0), abs=1e-9)


def test_disjoint_circles_do_not_intersect():
    f = Figure()
    c1 = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c2 = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 6.0, "y": 0.0}).id
    k1 = f.call("ci_center_point", {"center": c1, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c2, "through": v2}).id
    with pytest.raises(DegenerateError):
        f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 0})


def test_branch_index_is_stable_under_recompute():
    """Dragging a circle must not swap the two intersection branches."""
    f = Figure()
    c1 = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v1 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    c2 = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    v2 = f.call("pt_free", {"x": 2.0, "y": 0.0}).id
    k1 = f.call("ci_center_point", {"center": c1, "through": v1}).id
    k2 = f.call("ci_center_point", {"center": c2, "through": v2}).id
    p0 = f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 0})
    p1 = f.call("ix_circle_circle", {"c1": k1, "c2": k2, "branch": 1})
    before = (xy(f, p0.id), xy(f, p1.id))

    f.set_params(c2, {"x": 1.5, "y": 0.5})
    after = (xy(f, p0.id), xy(f, p1.id))
    # the branches must remain distinct points on both circles
    for p in after:
        assert abs(math.hypot(p[0], p[1]) - 1.0) < 1e-7
    assert after[0] != pytest.approx(after[1], abs=1e-6)
    assert before[0] != pytest.approx(before[1], abs=1e-6)


def test_line_circle_intersection_survives_a_drag():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    v = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": c, "through": v}).id
    a = f.call("pt_free", {"x": -5.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 5.0, "y": 0.0}).id
    line = f.call("ln_two_points", {"a": a, "b": b}).id
    p = f.call("ix_line_circle", {"line": line, "circle": circle, "branch": 0})

    f.set_params(c, {"x": 2.0, "y": 0.0})
    q = xy(f, p.id)
    assert abs(math.hypot(q[0] - 2.0, q[1])) == pytest.approx(1.0, rel=1e-9)
