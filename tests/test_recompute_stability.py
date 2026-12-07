"""Tests that the dependency graph stays correct under recompute.

These exercise the property the whole tool depends on: move a free point, and
every derived object must follow, exactly and reproducibly.
"""

import math

import pytest

from geometer_mcp.core import Figure

TOL = 1e-9


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def xy(f, obj_id):
    s = f.objs[obj_id].state
    return (s["x"], s["y"])


def test_moving_a_vertex_updates_every_derived_object():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    mid = f.call("pt_midpoint", {"a": a.id, "b": b.id})
    circum = f.call("pt_circumcenter", {"a": a.id, "b": b.id, "c": c.id})
    ortho = f.call("pt_orthocenter", {"a": a.id, "b": b.id, "c": c.id})

    f.objs[a.id].params.update({"x": 1.0, "y": 1.0})
    f.compute()

    # midpoint of A and B
    assert xy(f, mid.id) == pytest.approx((2.5, 0.5), abs=1e-9)
    # circumcentre of the new triangle
    o = xy(f, circum.id)
    assert dist(o, (1.0, 1.0)) == pytest.approx(dist(o, (4.0, 0.0)), rel=1e-9)
    # orthocentre
    h = xy(f, ortho.id)
    side = (0.0 - 4.0, 3.0 - 0.0)
    v = (h[0] - 1.0, h[1] - 1.0)
    assert v[0] * side[0] + v[1] * side[1] == pytest.approx(0.0, abs=1e-9)


def test_recompute_is_order_independent():
    """Building the same figure in a different order gives the same numbers."""
    f1 = Figure()
    a1 = f1.call("pt_free", {"x": 1.0, "y": 2.0})
    b1 = f1.call("pt_free", {"x": 5.0, "y": 1.0})
    c1 = f1.call("pt_free", {"x": 3.0, "y": 6.0})
    f1.call("pt_circumcenter", {"a": a1.id, "b": b1.id, "c": c1.id})

    f2 = Figure()
    c2 = f2.call("pt_free", {"x": 3.0, "y": 6.0})
    a2 = f2.call("pt_free", {"x": 1.0, "y": 2.0})
    b2 = f2.call("pt_free", {"x": 5.0, "y": 1.0})
    f2.call("pt_circumcenter", {"a": a2.id, "b": b2.id, "c": c2.id})

    assert f1.objs[f1.list_objects()[-1]["id"]].state == f2.objs[
        f2.list_objects()[-1]["id"]
    ].state


def test_recompute_gives_the_same_answer_as_a_fresh_build():
    """A dragged figure and a freshly built one agree."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 1.0, "y": 3.0})
    g1 = f.call("pt_centroid", {"a": a.id, "b": b.id, "c": c.id})
    before = xy(f, g1.id)

    f.objs[b.id].params.update({"x": 10.0, "y": 2.0})
    f.compute()
    after = xy(f, g1.id)

    fresh = Figure()
    na = fresh.call("pt_free", {"x": 0.0, "y": 0.0})
    nb = fresh.call("pt_free", {"x": 10.0, "y": 2.0})
    nc = fresh.call("pt_free", {"x": 1.0, "y": 3.0})
    ng = fresh.call("pt_centroid", {"a": na.id, "b": nb.id, "c": nc.id})
    assert xy(fresh, ng.id) == pytest.approx(after, abs=1e-9)
    assert before != pytest.approx(after, abs=1e-6)


def test_chained_dependencies_recompute_in_order():
    """A -> B -> C chains must update bottom-up."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 10.0, "y": 0.0})
    mid = f.call("pt_midpoint", {"a": a.id, "b": b.id})
    quarter = f.call("pt_midpoint", {"a": a.id, "b": mid.id})
    eighth = f.call("pt_midpoint", {"a": a.id, "b": quarter.id})

    assert xy(f, eighth.id) == pytest.approx((1.25, 0.0), abs=1e-9)

    f.objs[b.id].params.update({"x": 20.0})
    f.compute()
    assert xy(f, mid.id) == pytest.approx((10.0, 0.0), abs=1e-9)
    assert xy(f, quarter.id) == pytest.approx((5.0, 0.0), abs=1e-9)
    assert xy(f, eighth.id) == pytest.approx((2.5, 0.0), abs=1e-9)


def test_circle_and_line_state_follow_their_defining_points():
    f = Figure()
    c = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 1.0, "y": 0.0})
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 1.0, "y": 1.0})
    circle = f.call("ci_center_point", {"center": c.id, "through": v.id})
    line = f.call("ln_two_points", {"a": a.id, "b": b.id})

    f.objs[v.id].params.update({"x": 5.0})
    f.objs[b.id].params.update({"x": 2.0, "y": 1.0})
    f.compute()

    assert f.objs[circle.id].state["r"] == pytest.approx(5.0, abs=1e-9)
    assert f.objs[line.id].state["b"] == pytest.approx((2.0, 1.0), abs=1e-9)


def test_json_roundtrip_preserves_states():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    f.call("pt_circumcenter", {"a": a.id, "b": b.id, "c": c.id})

    g = Figure.from_json(f.to_json())
    assert g.list_objects() == f.list_objects()


def test_json_roundtrip_after_a_drag_reproduces_the_dragged_state():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    f.call("pt_incenter", {"a": a.id, "b": b.id, "c": c.id})

    f.objs[c.id].params.update({"x": 1.0, "y": 5.0})
    f.compute()

    g = Figure.from_json(f.to_json())
    assert g.list_objects() == f.list_objects()


def test_undo_restores_the_pre_drag_geometry():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    g = f.call("pt_centroid", {"a": a.id, "b": b.id, "c": c.id})
    before = xy(f, g.id)

    f.set_params(c.id, {"x": 9.0, "y": 9.0})
    assert xy(f, g.id) != pytest.approx(before, abs=1e-6)

    f.undo()
    # the undo stack restores the pre-drag snapshot
    assert xy(f, g.id) == pytest.approx(before, abs=1e-9)
    assert len(f.objs) == 4


def test_many_sequential_drags_stay_consistent():
    """Drag a vertex around and check the invariants hold at every step."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 1.0, "y": 3.0})
    circum = f.call("pt_circumcenter", {"a": a.id, "b": b.id, "c": c.id})
    incenter = f.call("pt_incenter", {"a": a.id, "b": b.id, "c": c.id})

    for i in range(40):
        t = i / 39.0
        f.objs[a.id].params.update({"x": 3.0 * t, "y": 2.0 * t})
        f.compute()

        o = xy(f, circum.id)
        i_pt = xy(f, incenter.id)
        assert dist(o, xy(f, a.id)) == pytest.approx(dist(o, xy(f, b.id)), rel=1e-7)
        assert dist(o, xy(f, b.id)) == pytest.approx(dist(o, xy(f, c.id)), rel=1e-7)

        # the incentre stays equidistant from the three sides
        def to_line(p, u, v):
            d = (v[0] - u[0], v[1] - u[1])
            n = abs(d[0] * (p[1] - u[1]) - d[1] * (p[0] - u[0])) / dist(u, v)
            return n

        d1 = to_line(i_pt, xy(f, a.id), xy(f, b.id))
        d2 = to_line(i_pt, xy(f, b.id), xy(f, c.id))
        d3 = to_line(i_pt, xy(f, c.id), xy(f, a.id))
        assert d1 == pytest.approx(d2, rel=1e-7)
        assert d2 == pytest.approx(d3, rel=1e-7)


def test_a_driven_figure_can_be_rebuilt_from_its_json():
    """The pentagon-style workflow: build, drag, save, reload, drag again."""
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": centre.id, "through": v.id})
    p = f.call("pt_on_circle", {"circle": circle.id, "angle": 45.0})
    assert xy(f, p.id) == pytest.approx(
        (math.cos(math.radians(45)), math.sin(math.radians(45))), abs=1e-9
    )

    saved = f.to_json()
    g = Figure.from_json(saved)
    gp = g.list_objects()[-1]
    assert gp["state"]["x"] == pytest.approx(math.cos(math.radians(45)), abs=1e-9)

    # dragging the centre moves the circle and everything on it; the radius is
    # |centre - through|, so it changes with the centre
    f.set_params(centre.id, {"x": 3.0, "y": 4.0})
    radius = ((3.0 - 1.0) ** 2 + (4.0 - 0.0) ** 2) ** 0.5
    assert xy(f, p.id) == pytest.approx(
        (3.0 + radius * math.cos(math.radians(45)), 4.0 + radius * math.sin(math.radians(45))),
        abs=1e-9,
    )
