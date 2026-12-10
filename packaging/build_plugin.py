"""Build the Windows ChatGPT desktop plugin package.

Produces ``dist/Geometer-Plugin-Windows.zip`` containing the plugin folder
(manifest, skills, assets and a self-contained server executable), the
one-click installer, and the teacher's README.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "packaging"
BUILD = ROOT / "build" / "geometer-plugin"
DIST = ROOT / "dist" / "geometer-plugin"
ZIP = ROOT / "dist" / "Geometer-Plugin-Windows.zip"

INSTALLER_FILES = (
    "install.ps1",
    "Install Geometer.bat",
    "Uninstall Geometer.bat",
    "Update Geometer.bat",
    "update.ps1",
    "README-FIRST.txt",
)


def version() -> str:
    for line in (ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        if line.startswith("version = "):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("could not read version from pyproject.toml")


def build_exe() -> None:
    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--name",
        "geometer-mcp",
        "--distpath",
        str(BUILD / "pyinstaller"),
        "--workpath",
        str(BUILD / "work"),
        "--specpath",
        str(BUILD),
        "--paths",
        str(ROOT / "src"),
        "--hidden-import",
        "matplotlib.backends.backend_agg",
        "--hidden-import",
        "matplotlib.backends.backend_svg",
        "--exclude-module",
        "tkinter",
        str(PACK / "launcher.py"),
    ]
    subprocess.run(command, check=True, cwd=ROOT)


def assemble() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    shutil.copytree(PACK / "plugin", DIST / "plugin")
    shutil.copytree(ROOT / "skills", DIST / "plugin" / "skills")
    shutil.copytree(BUILD / "pyinstaller" / "geometer-mcp", DIST / "plugin" / "server")
    for name in INSTALLER_FILES:
        shutil.copy2(PACK / name, DIST / name)
    shutil.copy2(ROOT / "README.md", DIST / "README.md")
    shutil.copy2(ROOT / "LICENSE", DIST / "LICENSE")

    (DIST / "BUILD-INFO.txt").write_text(
        f"Geometer {version()}\n"
        f"Built {date.today().isoformat()}\n"
        "Windows desktop-only plugin for the ChatGPT desktop app.\n",
        encoding="utf-8",
    )


def make_zip() -> None:
    ZIP.parent.mkdir(parents=True, exist_ok=True)
    if ZIP.exists():
        ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(DIST.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(DIST))


def main() -> None:
    subprocess.run(
        [sys.executable, str(PACK / "make_assets.py")], check=True, cwd=ROOT
    )
    build_exe()
    assemble()
    make_zip()
    size = ZIP.stat().st_size / (1024 * 1024)
    print(f"plugin folder: {DIST}")
    print(f"zip: {ZIP} ({size:.1f} MB)")


if __name__ == "__main__":
    main()
