"""Optional update checks against GitHub Releases.

Nothing here runs at import time or on startup. The core geometry library makes
no network calls; these functions run only when the ``check_for_updates`` tool
(or the Update Geometer button) is explicitly used.
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

from . import __version__

DEFAULT_REPO = "JamesonMa/geometer-mcp"
ASSET_NAME = "Geometer-Plugin-Windows.zip"


def _repo() -> str:
    override = os.environ.get("GEOMETER_UPDATE_REPO")
    if override:
        return override
    for candidate in (Path.cwd() / "update.json",):
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("repo"):
            return str(data["repo"])
    return DEFAULT_REPO


def parse_version(text: str) -> tuple[int, int, int]:
    """A tolerant X.Y.Z parser; pre-release suffixes are ignored."""
    cleaned = str(text).strip().lstrip("vV").split("-")[0].split("+")[0]
    parts = []
    for piece in cleaned.split(".")[:3]:
        try:
            parts.append(int(piece))
        except ValueError:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)  # type: ignore[return-value]


def is_newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


def fetch_latest(repo: str | None = None, timeout: float = 5.0) -> dict:
    repo = repo or _repo()
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"geometer-mcp/{__version__}",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    latest = str(data.get("tag_name") or data.get("name") or "")
    asset = next(
        (item for item in data.get("assets", []) if item.get("name") == ASSET_NAME),
        None,
    )
    return {
        "repo": repo,
        "current": __version__,
        "latest": latest,
        "update_available": bool(latest) and is_newer(latest, __version__),
        "release_url": data.get("html_url"),
        "download_url": asset.get("browser_download_url") if asset else None,
        "asset": ASSET_NAME,
    }


def check_for_updates(timeout: float = 5.0) -> dict:
    try:
        return fetch_latest(timeout=timeout)
    except Exception as exc:  # noqa: BLE001 - an offline check is not fatal
        return {
            "repo": _repo(),
            "current": __version__,
            "latest": None,
            "update_available": False,
            "error": f"{type(exc).__name__}: {exc}",
            "asset": ASSET_NAME,
        }
