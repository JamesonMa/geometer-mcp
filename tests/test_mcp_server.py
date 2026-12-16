"""Tests for the generated MCP tool surface and the server session."""

import sys
from pathlib import Path

import pytest

from geometer_mcp.errors import UnknownOpError
from geometer_mcp.fixtures import build_pentagon
from geometer_mcp.mcp.server import META_NAMES, GeometerServer
from geometer_mcp.registry import REGISTRY

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def test_every_registry_op_has_a_tool_with_a_schema():
    server = GeometerServer()
    tools = {tool["name"]: tool for tool in server.list_tools()}

    assert set(tools) == set(REGISTRY) | META_NAMES
    assert len(tools) == len(REGISTRY) + len(META_NAMES) - 1
    for name in REGISTRY:
        assert name in tools, f"missing tool for {name}"
    for tool in tools.values():
        schema = tool["inputSchema"]
        assert schema["type"] == "object"
        assert schema["properties"] is not None


def test_construct_and_measure_over_the_tool_surface():
    server = GeometerServer()
    a = server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    b = server.call_tool("pt_free", {"x": 3.0, "y": 4.0})
    distance = server.call_tool("ms_distance", {"a": a["id"], "b": b["id"]})

    assert distance["state"]["value"] == 5.0
    assert distance["state"]["kind"] == "number"


def test_batch_executes_several_calls():
    server = GeometerServer()
    calls = [
        {"tool": "pt_free", "args": {"x": float(i), "y": 0.0}} for i in range(5)
    ]
    results = server.call_tool("batch", {"calls": calls})

    assert len(results) == 5
    assert all(item["ok"] for item in results)
    assert len({item["result"]["id"] for item in results}) == 5


def test_compact_mode_hides_the_extended_families():
    full = {tool["name"] for tool in GeometerServer().list_tools()}
    compact = {tool["name"] for tool in GeometerServer(compact=True).list_tools()}

    assert len(compact) < len(full)
    assert "pt_free" in compact
    assert "batch" in compact
    assert "pg_regular" not in compact
    assert "cn_ellipse" not in compact


def test_catalog_lists_the_operations():
    server = GeometerServer()
    catalog = server.call_tool("catalog", {})
    text = catalog["markdown"]

    assert "pt_free" in text
    assert "|" in text


def test_snapshot_returns_a_png_and_a_summary():
    server = GeometerServer()
    a = server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 4.0, "y": 0.0})
    server.call_tool("fig_label", {"ref": a["id"], "label": "A"})
    snapshot = server.call_tool("snapshot", {"measurements": ["dist(A, p1)"]})

    assert snapshot["_image"].startswith(PNG_MAGIC)
    assert "A" in snapshot["summary"]


def test_snapshot_can_write_png_and_svg_files(tmp_path):
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 4.0, "y": 0.0})
    png_path = tmp_path / "out" / "figure.png"
    svg_path = tmp_path / "out" / "figure.svg"

    snapshot = server.call_tool(
        "snapshot",
        {
            "png_path": str(png_path),
            "svg_path": str(svg_path),
            "title": "Test figure",
            "summary_path": str(tmp_path / "out" / "summary.md"),
        },
    )

    assert snapshot["png_path"] == str(png_path.resolve())
    assert snapshot["svg_path"] == str(svg_path.resolve())
    assert png_path.read_bytes() == snapshot["_image"]
    assert "<svg" in svg_path.read_text(encoding="utf-8")
    assert "svg" not in snapshot  # still opt-in only
    assert "Test figure" in svg_path.read_text(encoding="utf-8")
    assert Path(snapshot["summary_path"]).read_text(encoding="utf-8") == snapshot["summary"]


def test_check_relation_meta_tool():
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 3.0, "y": 4.0})
    report = server.call_tool("check_relation", {"expr": "dist(p0, p1) == 5"})

    assert report["holds"] is True
    assert abs(report["residual"]) < 1e-9


def test_check_relation_can_run_exactly():
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 3.0, "y": 4.0})
    report = server.call_tool(
        "check_relation", {"expr": "dist(p0, p1) == 5", "exact": True}
    )
    assert report["exact"]["status"] == "verified"


def test_exact_check_meta_tool():
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 3.0, "y": 4.0})
    report = server.call_tool("exact_check", {"expr": "dist(p0, p1) == 5"})

    assert report["expression"] == "dist(p0, p1) == 5"
    assert report["holds"] is True
    assert report["status"] == "verified"


def test_drag_test_meta_tool_attaches_a_picture():
    report = GeometerServer(figure=build_pentagon()).call_tool(
        "drag_test",
        {
            "expr": "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)",
            "n": 5,
            "seed": 1,
        },
    )
    assert report["valid"] > 0
    assert report["holds"] == report["valid"]
    assert report["_image"].startswith(PNG_MAGIC)
    assert report["verdict"].startswith(f"Holds on {report['holds']}/{report['valid']}")


def test_drag_test_verdict_reports_a_failure():
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 3.0, "y": 4.0})
    report = server.call_tool("drag_test", {"expr": "dist(p0, p1) == 5", "n": 5})

    assert report["fails"] > 0
    assert report["verdict"].startswith(f"Fails on {report['fails']}")


def test_session_figure_tools():
    server = GeometerServer()
    created = server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("fig_label", {"ref": created["id"], "label": "A"})
    listing = server.call_tool("fig_list", {})
    assert any(item["label"] == "A" for item in listing["objects"])

    exported = server.call_tool("fig_export_json", {})
    assert exported["schema"] == 1

    server.call_tool("fig_new", {})
    assert server.call_tool("fig_list", {})["objects"] == []


def test_an_unknown_tool_is_an_error():
    server = GeometerServer()
    with pytest.raises(UnknownOpError):
        server.call_tool("no_such_tool", {})


def test_cli_version_and_help_flags(monkeypatch, capsys):
    from geometer_mcp import __version__
    from geometer_mcp.mcp import server as server_module

    monkeypatch.setattr(sys, "argv", ["geometer-mcp", "--version"])
    server_module.main()
    assert capsys.readouterr().out.strip() == f"geometer-mcp {__version__}"

    monkeypatch.setattr(sys, "argv", ["geometer-mcp", "--help"])
    server_module.main()
    assert "usage: geometer-mcp" in capsys.readouterr().out


def test_drag_test_can_save_the_image_to_disk(tmp_path):
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 3.0, "y": 0.0})
    target = tmp_path / "counterexample.png"
    report = server.call_tool(
        "drag_test",
        {"expr": "dist(p0, p1) == 5", "n": 5, "png_path": str(target)},
    )

    assert report["png_path"] == str(target.resolve())
    assert target.read_bytes().startswith(PNG_MAGIC)


def test_drag_test_many_returns_one_report_per_relation(tmp_path):
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 3.0, "y": 4.0})
    target = tmp_path / "worst.png"
    report = server.call_tool(
        "drag_test_many",
        {
            "exprs": ["dist(p0, p1) >= 0", "dist(p0, p1) == 3"],
            "n": 5,
            "png_path": str(target),
        },
    )

    assert len(report["results"]) == 2
    assert report["results"][0]["fails"] == 0
    assert report["results"][1]["fails"] > 0
    assert report["failing"] == 1
    assert report["image_for"] == "dist(p0, p1) == 3"
    assert report["png_path"] == str(target.resolve())
    assert target.read_bytes().startswith(PNG_MAGIC)


def test_drag_test_many_rejects_an_empty_list():
    with pytest.raises(ValueError):
        GeometerServer().call_tool("drag_test_many", {"exprs": []})


def test_cli_compact_flag_selects_the_smaller_surface(monkeypatch):
    from geometer_mcp.mcp import server as server_module

    captured = {}
    monkeypatch.setattr(server_module, "run_stdio", lambda server: captured.setdefault("compact", server.compact))
    monkeypatch.setattr(sys, "argv", ["geometer-mcp", "--compact"])
    server_module.main()
    assert captured["compact"] is True
