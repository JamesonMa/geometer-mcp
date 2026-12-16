"""Smoke the bundled Windows executable, when the plugin has been built.

Skipped in a clean checkout and on CI unless the packaging build has run.
"""

import base64
import json
import subprocess
from pathlib import Path

import pytest

from geometer_mcp.mcp.server import META_NAMES
from geometer_mcp.registry import REGISTRY

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "dist" / "geometer-plugin" / "plugin" / "server" / "geometer-mcp.exe"


@pytest.mark.skipif(not EXE.exists(), reason="build packaging/build_plugin.py first")
def test_the_bundled_exe_speaks_mcp_and_bundles_the_heavy_dependencies():
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "pt_free", "arguments": {"x": 0.0, "y": 0.0}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "pt_free", "arguments": {"x": 3.0, "y": 4.0}},
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "ms_distance", "arguments": {"a": "p0", "b": "p1"}},
        },
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {
                "name": "check_relation",
                "arguments": {"expr": "dist(p0, p1) == 5", "exact": True},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {"name": "snapshot", "arguments": {}},
        },
    ]
    payload = "\n".join(json.dumps(message) for message in messages) + "\n"
    process = subprocess.run(
        [str(EXE)],
        input=payload.encode(),
        capture_output=True,
        timeout=240,
        check=False,
    )
    lines = [json.loads(line) for line in process.stdout.decode().splitlines() if line.strip()]
    assert len(lines) == len(messages), process.stderr.decode()[-3000:]

    assert lines[0]["result"]["serverInfo"]["name"] == "geometer-mcp"
    bundled_tools = {tool["name"] for tool in lines[1]["result"]["tools"]}
    # test-only ops (registered by conftest.py) are not bundled in the exe.
    expected_tools = {
        name for name, spec in REGISTRY.items() if spec.family != "test"
    } | META_NAMES
    assert bundled_tools == expected_tools

    distance = json.loads(lines[4]["result"]["content"][0]["text"])
    assert distance["state"]["value"] == 5.0

    relation = json.loads(lines[5]["result"]["content"][0]["text"])
    assert relation["exact"]["status"] == "verified"

    content = lines[6]["result"]["content"]
    image = next(block for block in content if block["type"] == "image")
    assert base64.b64decode(image["data"]).startswith(b"\x89PNG\r\n\x1a\n")
