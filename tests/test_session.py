from geometer_mcp.core import Figure
from geometer_mcp.ops import session


def test_fig_new_empty():
    f = session.fig_new()
    assert isinstance(f, Figure)
    assert f.objs == {}


def test_undo_redo():
    f = session.fig_new()
    f.call("pt_free", {"x": 0.0, "y": 0.0})
    assert len(f.objs) == 1

    session.fig_undo(f)
    assert len(f.objs) == 0

    session.fig_redo(f)
    assert len(f.objs) == 1


def test_clone_is_independent():
    f = session.fig_new()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    g = session.fig_clone(f)

    g.objs[a.id].params["x"] = 9.0
    assert f.objs[a.id].params["x"] == 0.0


def test_delete_cascades():
    f = session.fig_new()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    f.call("test_double", {"a": a.id})
    assert len(f.objs) == 2

    session.fig_delete(f, a.id)
    assert f.objs == {}


def test_fig_label_and_list():
    f = session.fig_new()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    session.fig_label(f, a.id, "P")

    items = session.fig_list(f)
    assert items == [{"id": a.id, "kind": "free_point", "label": "P", "state": {"x": 0.0, "y": 0.0}}]
