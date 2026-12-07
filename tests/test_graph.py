import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import DuplicateLabelError, UnknownObjectError


def test_free_point_is_input():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 2.0})
    assert a.kind == "free_point"
    assert a.state == {"x": 1.0, "y": 2.0}


def test_derived_object_recomputes_when_parameter_changes():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 2.0})
    d = f.call("test_double", {"a": a.id})
    assert d.state == {"x": 2.0, "y": 4.0}

    f.objs[a.id].params.update({"x": 3.0, "y": 5.0})
    f.compute()
    assert f.objs[d.id].state == {"x": 6.0, "y": 10.0}


def test_resolve_by_id_and_label():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    f.set_label(a.id, "A")
    assert f.resolve("A").id == a.id
    assert f.resolve(a.id).id == a.id


def test_unknown_ref_raises():
    f = Figure()
    with pytest.raises(UnknownObjectError):
        f.resolve("nope")


def test_duplicate_label_raises():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 1.0, "y": 1.0})
    f.set_label(a.id, "A")
    with pytest.raises(DuplicateLabelError):
        f.set_label(b.id, "A")


def test_to_json_roundtrip():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 2.0})
    f.call("test_double", {"a": a.id})

    d = f.to_json()
    g = Figure.from_json(d)
    assert g.to_json() == d
    assert g.objs  # states were recomputed on load
