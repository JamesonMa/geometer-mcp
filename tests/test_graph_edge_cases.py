import pytest

from geometer_mcp.core import Figure, Obj
from geometer_mcp.errors import (
    DegenerateError,
    DuplicateLabelError,
    DuplicateObjectError,
    UnknownObjectError,
    UnknownOpError,
)


def test_call_normalizes_label_refs_to_ids():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 2.0})
    f.set_label(a.id, "A")

    d = f.call("test_double", {"a": "A"})

    assert d.params["a"] == a.id
    assert d.deps == (a.id,)
    assert d.state == {"x": 2.0, "y": 4.0}


def test_add_rejects_duplicate_label():
    f = Figure()
    f.add(Obj(id="p0", kind="point", label="A"))
    with pytest.raises(DuplicateLabelError):
        f.add(Obj(id="p1", kind="point", label="A"))


def test_cycle_detected():
    f = Figure()
    f.add(Obj(id="p0", kind="point", op="test_double", params={"a": "p1"}))
    f.add(Obj(id="p1", kind="point", op="test_double", params={"a": "p0"}))
    with pytest.raises(DegenerateError):
        f.compute()


def test_missing_dep_raises():
    f = Figure()
    f.add(Obj(id="p0", kind="point", op="test_double", params={"a": "p9"}))
    with pytest.raises(UnknownObjectError):
        f.compute()


def test_duplicate_id_rejected():
    f = Figure()
    f.add(Obj(id="p0", kind="point"))
    with pytest.raises(DuplicateObjectError):
        f.add(Obj(id="p0", kind="point"))


def test_resolve_prefers_id_over_label():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 1.0, "y": 1.0})
    f.set_label(a.id, b.id)
    assert f.resolve(b.id).id == b.id


def test_unknown_op():
    f = Figure()
    with pytest.raises(UnknownOpError):
        f.call("nope", {})


def test_cascade_delete_chain():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 1.0})
    b = f.call("test_double", {"a": a.id})
    f.call("test_double", {"a": b.id})

    f.delete(a.id)
    assert f.objs == {}


def test_undo_stack_capped():
    f = Figure()
    for i in range(105):
        f.call("pt_free", {"x": float(i), "y": 0.0})
    assert len(f._undo) <= 100


def test_new_mutation_clears_redo():
    f = Figure()
    f.call("pt_free", {"x": 0.0, "y": 0.0})
    f.undo()
    assert len(f._redo) == 1

    f.call("pt_free", {"x": 1.0, "y": 0.0})
    assert f._redo == []


def test_topological_add_out_of_order():
    f = Figure()
    f.add(Obj(id="p1", kind="point", op="test_double", params={"a": "p0"}))
    f.add(Obj(id="p0", kind="free_point", op="pt_free", params={"x": 1.0, "y": 2.0}))
    f.compute()

    assert f.objs["p1"].state == {"x": 2.0, "y": 4.0}


def test_label_roundtrip_and_counter():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    f.set_label(a.id, "A")

    g = Figure.from_json(f.to_json())
    assert g.resolve("A").id == a.id

    fresh = g.call("pt_free", {"x": 1.0, "y": 0.0})
    assert fresh.id == "p1"


def test_undo_then_redo_restores_state():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    d = f.call("test_double", {"a": a.id})

    f.undo()
    assert d.id not in f.objs
    f.redo()

    assert d.id in f.objs
    assert f.objs[d.id].state == {"x": 0.0, "y": 0.0}


def test_clear_then_undo():
    f = Figure()
    f.call("pt_free", {"x": 0.0, "y": 0.0})
    f.clear()
    assert f.objs == {}

    f.undo()
    assert len(f.objs) == 1


def test_undo_and_redo_report_whether_anything_changed():
    from geometer_mcp.core import Figure

    f = Figure()
    assert f.undo() is False
    assert f.redo() is False
    f.call("pt_free", {"x": 0.0, "y": 0.0})
    assert f.undo() is True
    assert f.undo() is False
    assert f.redo() is True
    assert f.redo() is False
