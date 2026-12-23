"""Build NeonBreaker.exe and the Windows x64 release zip.

Usage:
    .venv\\Scripts\\python.exe -m pip install -r requirements-build.txt
    .venv\\Scripts\\python.exe packaging\\build_windows.py

Set RELEASE_VERSION to override the version from neon_breaker/version.py.
"""

from __future__ import annotations

import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from neon_breaker.version import VERSION as PACKAGE_VERSION  # noqa: E402

APP_NAME = "NeonBreaker"
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"
PACKAGING_DIR = Path(__file__).resolve().parent

ICON_PATH = PACKAGING_DIR / "neon_breaker.ico"
BUNDLED_README = PACKAGING_DIR / "README.txt"
LICENSE_FILE = ROOT / "LICENSE"


def current_version() -> str:
    """Return the semantic version to stamp into build outputs."""
    raw = os.environ.get("RELEASE_VERSION", "").strip() or PACKAGE_VERSION
    return raw[1:] if raw.startswith("v") else raw


def _version_quad(version: str) -> tuple[int, int, int, int]:
    parts: list[int] = []
    for chunk in version.split(".")[:4]:
        digits = "".join(ch for ch in chunk if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 4:
        parts.append(0)
    return parts[0], parts[1], parts[2], parts[3]


def version_info_text(version: str) -> str:
    """Generate the PyInstaller VSVersionInfo resource for ``version``."""
    major, minor, patch, build = _version_quad(version)
    quad = f"({major}, {minor}, {patch}, {build})"
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={quad},
    prodvers={quad},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0),
  ),
  kids=[
    StringFileInfo(
      [
        StringTable(
          "040904B0",
          [
            StringStruct("CompanyName", "Chanila Vidmal Wijayasundara"),
            StringStruct("FileDescription", "Neon Breaker"),
            StringStruct("FileVersion", "{version}"),
            StringStruct("InternalName", "NeonBreaker"),
            StringStruct("LegalCopyright", "Copyright (c) 2026 Chanila Vidmal Wijayasundara"),
            StringStruct("OriginalFilename", "NeonBreaker.exe"),
            StringStruct("ProductName", "Neon Breaker"),
            StringStruct("ProductVersion", "{version}"),
          ],
        )
      ]
    ),
    VarFileInfo([VarStruct("Translation", [1033, 1200])]),
  ],
)
"""


def main() -> int:
    if sys.platform != "win32":
        print("This build script targets Windows. Use a Windows machine, VM, or CI runner.")
        return 1

    try:
        import PyInstaller.__main__ as pyinstaller
    except ImportError:
        print("PyInstaller is not installed. Run: pip install -r requirements-build.txt")
        return 1

    for required in (ROOT / "main.py", ICON_PATH, BUNDLED_README, LICENSE_FILE):
        if not required.is_file():
            print(f"Missing build input: {required}")
            return 1

    version = current_version()
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    version_info_path = BUILD_DIR / "version_info.txt"
    version_info_path.write_text(version_info_text(version), encoding="utf-8")

    exe_path = DIST_DIR / f"{APP_NAME}.exe"
    zip_path = DIST_DIR / f"{APP_NAME}-v{version}-windows-x64.zip"
    for old_artifact in (exe_path, zip_path):
        if old_artifact.exists():
            old_artifact.unlink()

    print(f"Building Neon Breaker {version} ...")
    pyinstaller.run(
        [
            "--noconfirm",
            "--clean",
            "--onefile",
            "--windowed",
            "--name",
            APP_NAME,
            "--icon",
            str(ICON_PATH),
            "--version-file",
            str(version_info_path),
            "--distpath",
            str(DIST_DIR),
            "--workpath",
            str(BUILD_DIR / "pyinstaller"),
            "--specpath",
            str(BUILD_DIR),
            str(ROOT / "main.py"),
        ]
    )

    if not exe_path.is_file():
        print(f"Build finished without producing {exe_path}")
        return 1

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.write(exe_path, arcname=exe_path.name)
        archive.write(BUNDLED_README, arcname="README.txt")
        archive.write(LICENSE_FILE, arcname="LICENSE")

    print()
    print(f"Version: {version}")
    print(f"Executable: {exe_path} ({exe_path.stat().st_size / (1024 * 1024):.2f} MB)")
    print(f"Release zip: {zip_path} ({zip_path.stat().st_size / (1024 * 1024):.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
