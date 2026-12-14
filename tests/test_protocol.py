"""Tests for the JSON-RPC protocol layer."""

import json
import os
import subprocess
import sys
from pathlib import Path

from geometer_mcp.mcp.server import GeometerServer

ROOT = Path(__file__).resolve().parents[1]


def test_initialize_handshake_in_process():
    server = GeometerServer()
    response = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})

    assert response["jsonrpc"] == "2.0"
    assert response["id"] == 1
    result = response["result"]
    assert result["protocolVersion"] == "2025-11-25"
    assert result["serverInfo"]["name"] == "geometer-mcp"
    assert "tools" in result["capabilities"]
    assert "drag_test" in result["instructions"]
    assert "never 'proved'" in result["instructions"]


def test_initialize_echoes_a_supported_requested_version():
    server = GeometerServer()
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18"},
        }
    )
    assert response["result"]["protocolVersion"] == "2025-06-18"


def test_notifications_get_no_response():
    server = GeometerServer()
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_an_unknown_method_is_an_error():
    server = GeometerServer()
    response = server.handle({"jsonrpc": "2.0", "id": 2, "method": "no/such", "params": {}})
    assert response["error"]["code"] == -32601


def test_tools_list_in_process():
    server = GeometerServer()
    response = server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}})
    tools = response["result"]["tools"]
    assert any(tool["name"] == "pt_free" for tool in tools)


def test_tools_call_in_process():
    server = GeometerServer()
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "pt_free", "arguments": {"x": 1.0, "y": 2.0}},
        }
    )
    assert response["result"]["isError"] is False
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["kind"] == "free_point"
    assert payload["state"] == {"x": 1.0, "y": 2.0}


def run_server(messages, env_extra=None):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    env.pop("GEOMETER_COMPACT", None)
    env.update(env_extra or {})
    proc = subprocess.Popen(
        [sys.executable, "-m", "geometer_mcp"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(ROOT),
        env=env,
    )
    payload = "\n".join(json.dumps(message) for message in messages) + "\n"
    out, err = proc.communicate(payload.encode(), timeout=60)
    lines = [line for line in out.decode().splitlines() if line.strip()]
    return [json.loads(line) for line in lines], err.decode()


def test_initialize_handshake_over_stdio():
    responses, err = run_server(
        [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}]
    )
    assert len(responses) == 1, err
    assert responses[0]["result"]["protocolVersion"] == "2025-11-25"


def test_two_requests_are_newline_delimited():
    responses, err = run_server(
        [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        ]
    )
    assert len(responses) == 2, err
    assert responses[0]["id"] == 1
    assert responses[1]["id"] == 2


def test_end_to_end_construct_and_measure_over_stdio():
    responses, err = run_server(
        [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "pt_free", "arguments": {"x": 0.0, "y": 0.0}},
            },
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "pt_free", "arguments": {"x": 3.0, "y": 4.0}},
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "ms_distance", "arguments": {"a": "p0", "b": "p1"}},
            },
        ]
    )
    assert len(responses) == 4, err
    distance = json.loads(responses[-1]["result"]["content"][0]["text"])
    assert distance["state"]["value"] == 5.0


def test_compact_mode_over_stdio():
    responses, _err = run_server(
        [{"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}],
        env_extra={"GEOMETER_COMPACT": "1"},
    )
    names = {tool["name"] for tool in responses[0]["result"]["tools"]}
    assert "pt_free" in names
    assert "cn_ellipse" not in names


def test_a_tool_error_returns_a_response_and_keeps_the_session():
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 1.0, "y": 0.0})

    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "check_relation",
                "arguments": {"expr": "1/(dist(p0, p1) - 1)"},
            },
        }
    )
    assert "error" in response
    assert response["id"] == 1

    # the session is still usable
    still_alive = server.handle({"jsonrpc": "2.0", "id": 2, "method": "ping", "params": {}})
    assert still_alive["result"] == {}


def test_a_bad_relation_does_not_kill_the_stdio_server():
    responses, err = run_server(
        [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "pt_free", "arguments": {"x": 0.0, "y": 0.0}},
            },
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "pt_free", "arguments": {"x": 1.0, "y": 0.0}},
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "check_relation",
                    "arguments": {"expr": "1/(dist(p0, p1) - 1)"},
                },
            },
            {"jsonrpc": "2.0", "id": 5, "method": "tools/list", "params": {}},
        ]
    )
    assert len(responses) == 5, err
    assert "error" in responses[3]
    assert "tools" in responses[4]["result"]
