"""Tests for the optional GitHub Releases update check."""

import json
from pathlib import Path

from geometer_mcp import __version__, updates
from geometer_mcp.mcp.server import GeometerServer

ROOT = Path(__file__).resolve().parents[1]


def test_version_comparison():
    assert updates.parse_version("v0.1.0") == (0, 1, 0)
    assert updates.parse_version("1.2.3-beta.1") == (1, 2, 3)
    assert updates.is_newer("v0.2.0", "0.1.9") is True
    assert updates.is_newer("v0.1.0", "0.1.0") is False
    assert updates.is_newer("0.0.9", "0.1.0") is False


def test_an_offline_check_is_reported_not_raised(monkeypatch):
    def offline(*args, **kwargs):
        raise OSError("network is offline")

    monkeypatch.setattr(updates.urllib.request, "urlopen", offline)
    report = updates.check_for_updates()

    assert report["current"] == __version__
    assert report["update_available"] is False
    assert "offline" in report["error"]


def test_a_release_is_parsed(monkeypatch):
    payload = {
        "tag_name": "v9.9.9",
        "html_url": "https://github.com/JamesonMa/geometer-mcp/releases/tag/v9.9.9",
        "assets": [
            {
                "name": updates.ASSET_NAME,
                "browser_download_url": "https://example.test/geometer.zip",
            }
        ],
    }

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return json.dumps(payload).encode()

    monkeypatch.setattr(
        updates.urllib.request, "urlopen", lambda *args, **kwargs: Response()
    )
    report = updates.fetch_latest()

    assert report["latest"] == "v9.9.9"
    assert report["update_available"] is True
    assert report["download_url"] == "https://example.test/geometer.zip"
    assert report["asset"] == updates.ASSET_NAME


def test_the_plugin_update_config_matches_the_package():
    config = json.loads(
        (ROOT / "packaging" / "plugin" / "update.json").read_text(encoding="utf-8")
    )
    assert config["repo"] == updates.DEFAULT_REPO
    assert config["asset"] == updates.ASSET_NAME


def test_the_update_tool_is_exposed():
    names = {tool["name"] for tool in GeometerServer().list_tools()}
    assert "check_for_updates" in names
