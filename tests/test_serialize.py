"""Tests for the JSON schema v1 serialization."""

import json

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.serialize import dumps, load, loads, save


def build_pentagon():
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    vertex = f.call("pt_free", {"x": 1.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": centre, "through": vertex})
    for name, angle in (("A", 90.0), ("B", 162.0), ("C", 234.0), ("D", 306.0), ("E", 18.0)):
        p = f.call(
            "pt_on_circle",
            {"circle": circle, "angle": angle, "range": [angle, angle]},
        )
        f.set_label(p.id, name)
    p = f.call(
        "pt_on_circle",
        {"circle": circle, "angle": 198.0, "range": [162.5, 233.5]},
    )
    f.set_label(p.id, "P")
    return f, p


def test_schema_version_and_relations_key():
    f, _p = build_pentagon()
    data = f.to_json()
    assert data["schema"] == 1
    assert data["relations"] == []
    assert isinstance(data["objects"], list)


def test_a_round_trip_is_byte_identical():
    f, _p = build_pentagon()
    text = dumps(f)
    again = dumps(loads(text))
    assert text == again


def test_the_parameter_range_survives():
    f, p = build_pentagon()
    g = loads(dumps(f))
    assert g.objs[p.id].params["range"] == [162.5, 233.5]


def test_loading_recomputes_the_same_states():
    f, _p = build_pentagon()
    g = loads(dumps(f))
    assert set(g.objs) == set(f.objs)
    for oid, obj in f.objs.items():
        for key, value in obj.state.items():
            other = g.objs[oid].state[key]
            if isinstance(value, (int, float, tuple)):
                assert other == pytest.approx(value, rel=1e-12, abs=1e-12)
            else:
                assert other == value


def test_ids_and_counters_are_stable():
    f, _p = build_pentagon()
    g = loads(dumps(f))
    before = sorted(f.objs)
    assert sorted(g.objs) == before
    new = g.call("pt_free", {"x": 5.0, "y": 5.0})
    assert new.id not in before


def test_save_and_load_a_file(tmp_path):
    f, p = build_pentagon()
    path = tmp_path / "pentagon.json"
    save(f, path)
    assert path.exists()
    g = load(path)
    assert dumps(g) == dumps(f)
    assert g.objs[p.id].params["range"] == [162.5, 233.5]


def test_the_construction_order_is_preserved():
    f, _p = build_pentagon()
    order = [entry["id"] for entry in f.to_json()["objects"]]
    g = loads(dumps(f))
    assert [entry["id"] for entry in g.to_json()["objects"]] == order


def test_undo_restores_the_range():
    f, p = build_pentagon()
    assert p.params["range"] == [162.5, 233.5]
    f.call("fig_range", {"ref": p, "lo": 0.0, "hi": 360.0})
    assert p.params["range"] == [0.0, 360.0]
    f.undo()
    assert f.objs[p.id].params.get("range") == [162.5, 233.5]


def test_macros_survive_a_round_trip():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    f.call("pt_free", {"x": 0.0, "y": 3.0})
    steps = [{"op": "pt_midpoint", "args": {"a": "$A", "b": "$B"}}]
    f.call("mc_define", {"name": "mid", "steps": steps})
    g = loads(dumps(f))
    assert g.macros == f.macros
    made = g.call("mc_apply", {"name": "mid", "bindings": {"A": a.id, "B": b.id}})
    assert len(made) == 1


def test_json_is_the_plain_schema_not_a_repr():
    f, _p = build_pentagon()
    data = json.loads(dumps(f))
    assert isinstance(data, dict)
    assert all(isinstance(entry["params"], dict) for entry in data["objects"])


def test_save_creates_parent_folders_and_round_trips(tmp_path):
    from geometer_mcp import serialize

    f = Figure()
    f.call("pt_free", {"x": 1.0, "y": 2.0})
    target = tmp_path / "nested" / "dir" / "figure.json"
    serialize.save(f, target)
    loaded = serialize.load(target)
    assert list(loaded.objs) == list(f.objs)


def test_save_and_load_expand_a_tilde(tmp_path, monkeypatch):
    from geometer_mcp import serialize

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))

    f = Figure()
    f.call("pt_free", {"x": 1.0, "y": 2.0})
    serialize.save(f, "~/figures/tilde.json")

    saved = home / "figures" / "tilde.json"
    assert saved.is_file()
    assert serialize.load("~/figures/tilde.json").to_json() == f.to_json()
    assert serialize.load(saved).to_json() == f.to_json()
