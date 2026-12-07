"""Moving a point must be a first-class, undoable operation."""

import pytest

from geometer_mcp.core import Figure


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def test_set_params_updates_the_object():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 2.0})
    f.set_params(a.id, {"x": 5.0, "y": 6.0})
    assert xy(f, a.id) == pytest.approx((5.0, 6.0), abs=1e-9)


def test_set_params_triggers_recompute_of_dependents():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    g = f.call("pt_centroid", {"a": a.id, "b": b.id, "c": c.id})

    f.set_params(c.id, {"x": 9.0, "y": 9.0})
    assert xy(f, g.id) == pytest.approx(((0 + 4 + 9) / 3, (0 + 0 + 9) / 3), abs=1e-9)


def test_undo_after_a_move_restores_the_previous_geometry():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    g = f.call("pt_centroid", {"a": a.id, "b": b.id, "c": c.id})
    before = xy(f, g.id)

    f.set_params(c.id, {"x": 9.0, "y": 9.0})
    assert xy(f, g.id) != pytest.approx(before, abs=1e-6)

    f.undo()
    assert xy(f, g.id) == pytest.approx(before, abs=1e-9)
    assert len(f.objs) == 4


def test_redo_after_undo_restores_the_moved_geometry():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    g = f.call("pt_centroid", {"a": a.id, "b": b.id, "c": c.id})
    before = xy(f, g.id)

    f.set_params(c.id, {"x": 9.0, "y": 9.0})
    moved = xy(f, g.id)

    f.undo()
    f.redo()
    assert xy(f, g.id) == pytest.approx(moved, abs=1e-9)
    assert xy(f, g.id) != pytest.approx(before, abs=1e-6)


def test_many_moves_each_undo_one_step():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    positions = []
    for i in range(1, 6):
        f.set_params(a.id, {"x": float(i), "y": 0.0})
        positions.append(xy(f, a.id))

    for expected in reversed(positions[:-1]):
        f.undo()
        assert xy(f, a.id) == pytest.approx(expected, abs=1e-9)

    f.undo()
    assert xy(f, a.id) == pytest.approx((0.0, 0.0), abs=1e-9)


def test_pt_move_operation():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 2.0})
    f.call("pt_move", {"p": a.id, "x": 7.0, "y": 8.0})
    assert xy(f, a.id) == pytest.approx((7.0, 8.0), abs=1e-9)


def test_pt_move_is_undoable():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 2.0})
    f.call("pt_move", {"p": a.id, "x": 7.0, "y": 8.0})
    f.undo()
    assert xy(f, a.id) == pytest.approx((1.0, 2.0), abs=1e-9)


def test_circle_radius_follows_its_centre_and_through_point():
    """Circle(c, v) has radius |cv|, so dragging the centre changes it."""
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": c.id, "through": v.id})
    assert f.objs[circle.id].state["r"] == pytest.approx(1.0, abs=1e-9)

    f.set_params(c.id, {"x": 3.0, "y": 4.0})
    # the through point did not move, so the radius is now |(3,4)-(1,0)|
    expected = ((3.0 - 1.0) ** 2 + (4.0 - 0.0) ** 2) ** 0.5
    assert f.objs[circle.id].state["r"] == pytest.approx(expected, rel=1e-9)


def test_point_on_circle_follows_a_moved_centre():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": c.id, "through": v.id})
    p = f.call("pt_on_circle", {"circle": circle.id, "angle": 90.0})
    assert xy(f, p.id) == pytest.approx((0.0, 1.0), abs=1e-9)

    # the radius is |centre - through| = |(10,20) - (1,0)| = sqrt(9^2+20^2)
    radius = (9.0**2 + 20.0**2) ** 0.5
    f.set_params(c.id, {"x": 10.0, "y": 20.0})
    assert xy(f, p.id) == pytest.approx((10.0, 20.0 + radius), abs=1e-9)
