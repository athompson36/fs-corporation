"""Build self-contained Windows x64 Setup.exe (NSIS) and Portable .zip installers."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from company import __version__
from packaging import (
    OUTPUT_DIR,
    PYPROJECT_DEPENDENCIES,
    ROOT,
    copy_app_payload,
    extract_standalone_python,
    fetch_standalone_python,
)
from packaging.build_icons import build_all_artwork
from packaging.build_macos import _prune_python_bloat

APP_NAME = "FS-Corporation"
NSI_SCRIPT = Path(__file__).resolve().parent / "windows" / "installer.nsi"


def install_wheels_into_site_packages(wheels_dir: Path, site_packages: Path, scripts_dir: Path | None = None) -> int:
    """Install downloaded binary/pure-Python wheels cleanly into a target site-packages folder."""
    site_packages.mkdir(parents=True, exist_ok=True)
    wheels = sorted(wheels_dir.glob("*.whl"))
    if not wheels:
        raise RuntimeError(f"No .whl files found in {wheels_dir}")

    for whl in wheels:
        with zipfile.ZipFile(whl, "r") as zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                parts = Path(member.filename).parts
                if not parts:
                    continue
                if parts[0].endswith(".data") and len(parts) >= 3:
                    section = parts[1]
                    rel = Path(*parts[2:])
                    if section in ("purelib", "platlib"):
                        dest = site_packages / rel
                    elif section == "scripts" and scripts_dir is not None:
                        dest = scripts_dir / rel
                    else:
                        continue
                else:
                    dest = site_packages / Path(*parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member, "r") as src, dest.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
    return len(wheels)


def _download_windows_wheels(wheels_dir: Path) -> None:
    wheels_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--dest",
            str(wheels_dir),
            "--platform",
            "win_amd64",
            "--python-version",
            "3.12",
            "--implementation",
            "cp",
            "--only-binary=:all:",
            *PYPROJECT_DEPENDENCIES,
        ],
        check=True,
    )


def _verify_windows_site_packages(site_packages: Path) -> None:
    # Ensure zero POSIX native extensions leaked into the Windows build
    posix_bins = [p for p in site_packages.rglob("*") if p.suffix in {".so", ".dylib"}]
    if posix_bins:
        raise RuntimeError(f"Unexpected POSIX binaries in Windows site-packages: {posix_bins[:5]}")
    # Ensure critical Windows native .pyd binaries exist
    pyds = {p.name.lower() for p in site_packages.rglob("*.pyd")}
    required_prefixes = ("_pydantic_core", "_rust", "_cffi_backend")
    for prefix in required_prefixes:
        if not any(name.startswith(prefix) for name in pyds):
            raise RuntimeError(f"Expected Windows .pyd starting with {prefix!r} in {site_packages}; got {sorted(pyds)[:10]}")


def _write_windows_launchers(stage_dir: Path) -> None:
    # Silent VBS launcher (zero console window flash when launched from Start Menu / Desktop)
    vbs = """Option Explicit
Dim fso, shell, baseDir, pyw, appDir, cmd
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
pyw = baseDir & "\\python\\pythonw.exe"
appDir = baseDir & "\\app"

Dim env
Set env = shell.Environment("PROCESS")
env("PYTHONNOUSERSITE") = "1"
env("PYTHONDONTWRITEBYTECODE") = "1"
env("PYTHONUTF8") = "1"
env("FS_CORP_APP_ROOT") = appDir

cmd = Chr(34) & pyw & Chr(34) & " -I -c " & Chr(34) & _
      "import os, sys; sys.path.insert(0, os.environ['FS_CORP_APP_ROOT']); " & _
      "from company.desktop_launcher import main; raise SystemExit(main(sys.argv[1:]))" & Chr(34)
shell.Run cmd, 0, False
"""
    (stage_dir / "Launch-FS-Corporation.vbs").write_text(vbs.replace("\n", "\r\n"), encoding="utf-8")

    # Silent VBS launcher for standalone native API Manager app
    api_vbs = """Option Explicit
Dim fso, shell, baseDir, pyw, appDir, cmd
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
pyw = baseDir & "\\python\\pythonw.exe"
appDir = baseDir & "\\app"

Dim env
Set env = shell.Environment("PROCESS")
env("PYTHONNOUSERSITE") = "1"
env("PYTHONDONTWRITEBYTECODE") = "1"
env("PYTHONUTF8") = "1"
env("FS_CORP_APP_ROOT") = appDir

cmd = Chr(34) & pyw & Chr(34) & " -I -c " & Chr(34) & _
      "import os, sys; sys.path.insert(0, os.environ['FS_CORP_APP_ROOT']); " & _
      "from company.api_manager_app import main; raise SystemExit(main(sys.argv[1:]))" & Chr(34)
shell.Run cmd, 0, False
"""
    (stage_dir / "Launch-API-Manager.vbs").write_text(api_vbs.replace("\n", "\r\n"), encoding="utf-8")

    # Command-line wrappers (fs-corporation.cmd + fs-corporation-api-manager.cmd)
    cmd = """@echo off
setlocal
set "BASE_DIR=%~dp0"
set "APP_DIR=%BASE_DIR%app"
set "PY_EXE=%BASE_DIR%python\\python.exe"
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
set "FS_CORP_APP_ROOT=%APP_DIR%"
"%PY_EXE%" -I -c "import os, sys; sys.path.insert(0, os.environ['FS_CORP_APP_ROOT']); from company.desktop_launcher import main; raise SystemExit(main(sys.argv[1:]))" %*
endlocal
"""
    (stage_dir / "fs-corporation.cmd").write_text(cmd.replace("\n", "\r\n"), encoding="utf-8")

    api_cmd = """@echo off
setlocal
set "BASE_DIR=%~dp0"
call "%BASE_DIR%fs-corporation.cmd" api-manager %*
endlocal
"""
    (stage_dir / "fs-corporation-api-manager.cmd").write_text(api_cmd.replace("\n", "\r\n"), encoding="utf-8")

    readme = f"""FS-Corporation {__version__} for Windows (x64)
==============================================

Launch:
  - Double-click the "FS-Corporation" Start Menu or Desktop shortcut
    (or Launch-FS-Corporation.vbs in the portable folder).
  - Or run from PowerShell / Command Prompt:
      fs-corporation              (launches control window + CEO Desk)
      fs-corporation --no-gui     (headless terminal mode)
      fs-corporation doctor       (prints runtime & data directory info)
      fs-corporation status       (prints persisted company status)

Data & Security:
  - Binds strictly to loopback http://127.0.0.1:8000 by default.
  - Stores your SQLite database and owner recovery token in:
      %LOCALAPPDATA%\\FS-Corporation\\
  - Use "Copy Owner Token" in the FS-Corporation control window to
    authenticate the CEO Desk.
  - Uninstalling removes the application files while preserving your
    data folder in %LOCALAPPDATA%\\FS-Corporation.
"""
    (stage_dir / "README-Windows.txt").write_text(readme.replace("\n", "\r\n"), encoding="utf-8")

    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    (stage_dir / "LICENSE.txt").write_text(notices.replace("\n", "\r\n"), encoding="utf-8")


def build_windows_stage(work_dir: Path) -> tuple[Path, dict[str, Path]]:
    stage_dir = work_dir / "win-stage"
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    art = build_all_artwork(work_dir / "artwork")
    shutil.copy2(art["ico"], stage_dir / f"{APP_NAME}.ico")
    shutil.copy2(art["api_manager_ico"], stage_dir / "API-Manager.ico")

    py_archive = fetch_standalone_python("windows-x64")
    py_dir = extract_standalone_python(py_archive, stage_dir)

    wheels_dir = work_dir / "win-wheels"
    _download_windows_wheels(wheels_dir)
    site_packages = py_dir / "Lib" / "site-packages"
    scripts_dir = py_dir / "Scripts"
    install_wheels_into_site_packages(wheels_dir, site_packages, scripts_dir=scripts_dir)
    _prune_python_bloat(py_dir, is_windows=True)
    _verify_windows_site_packages(site_packages)

    copy_app_payload(stage_dir / "app")
    _write_windows_launchers(stage_dir)
    return stage_dir, art


def build_windows_portable_zip(stage_dir: Path, out_zip: Path) -> Path:
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    if out_zip.exists():
        out_zip.unlink()
    prefix = f"{APP_NAME}-{__version__}-Windows-x64"
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file_path in sorted(stage_dir.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(stage_dir).as_posix()
                zf.write(file_path, f"{prefix}/{rel}")
    return out_zip


def build_windows_nsis_exe(stage_dir: Path, art_dir: Path, out_exe: Path) -> Path:
    makensis = shutil.which("makensis")
    if not makensis:
        raise RuntimeError("makensis (NSIS) not found on PATH; install nsis to build Windows Setup.exe")
    out_exe.parent.mkdir(parents=True, exist_ok=True)
    if out_exe.exists():
        out_exe.unlink()
    subprocess.run(
        [
            makensis,
            "-V2",
            f"-DAPP_VERSION={__version__}",
            f"-DSTAGE_DIR={stage_dir}",
            f"-DART_DIR={art_dir}",
            f"-DOUT_FILE={out_exe}",
            str(NSI_SCRIPT),
        ],
        check=True,
    )
    return out_exe


def build_windows_installers(out_dir: Path = OUTPUT_DIR) -> dict[str, Path]:
    with tempfile.TemporaryDirectory(prefix="fs-corp-win-") as td:
        work_dir = Path(td)
        stage_dir, art = build_windows_stage(work_dir)
        exe_path = build_windows_nsis_exe(
            stage_dir,
            art["ico"].parent,
            out_dir / f"{APP_NAME}-{__version__}-Windows-x64-Setup.exe",
        )
        zip_path = build_windows_portable_zip(
            stage_dir,
            out_dir / f"{APP_NAME}-{__version__}-Windows-x64-Portable.zip",
        )
        return {"exe": exe_path, "zip": zip_path}


if __name__ == "__main__":
    results = build_windows_installers()
    for kind, path in results.items():
        print(f"Built Windows {kind}: {path} ({path.stat().st_size:,} bytes)")
