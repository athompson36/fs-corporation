"""Build self-contained macOS .app, .dmg, and .pkg installers for FS-Corporation."""
from __future__ import annotations

import os
import plistlib
import shutil
import stat
import subprocess
import tempfile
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

BUNDLE_ID = "com.fscorporation.desktop"
API_MANAGER_BUNDLE_ID = "com.fscorporation.apimanager"
APP_NAME = "FS-Corporation"
API_MANAGER_NAME = "API Manager"
API_MANAGER_ICON_STEM = "API-Manager"


def _prune_python_bloat(py_dir: Path, is_windows: bool = False) -> None:
    """Remove stdlib test suites and demos to keep installer size crisp without removing runtime features."""
    lib_dir = py_dir / ("Lib" if is_windows else "lib/python3.12")
    for rel in ("test", "idlelib", "turtledemo", "ensurepip", "lib2to3", "tkinter/test", "ctypes/test", "sqlite3/test", "unittest/test"):
        target = lib_dir / rel
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
    for cache in py_dir.rglob("__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)


def _write_macos_launcher(dest: Path) -> None:
    script = """#!/bin/bash
set -euo pipefail

MACOS_DIR="$(cd "$(dirname "$0")" && pwd)"
RES_DIR="$(cd "$MACOS_DIR/../Resources" && pwd)"
PY_HOME="$RES_DIR/python"
APP_DIR="$RES_DIR/app"

unset VIRTUAL_ENV
unset CONDA_PREFIX
unset PYTHONHOME
unset PYTHONPATH

export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUTF8=1
export FS_CORP_APP_ROOT="$APP_DIR"

exec "$PY_HOME/bin/python3" -I -c "import os, sys; sys.path.insert(0, os.environ['FS_CORP_APP_ROOT']); from company.desktop_launcher import main; raise SystemExit(main(sys.argv[1:]))" "$@"
"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(script, encoding="utf-8")
    dest.chmod(dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _write_cli_wrapper(dest: Path, extra_args: str = "") -> None:
    arg_part = f" {extra_args}" if extra_args else ""
    script = f"""#!/bin/bash
set -euo pipefail
APP_EXEC="/Applications/FS-Corporation.app/Contents/MacOS/FS-Corporation"
if [ ! -x "$APP_EXEC" ]; then
  echo "FS-Corporation.app is not installed at /Applications/FS-Corporation.app" >&2
  exit 1
fi
exec "$APP_EXEC"{arg_part} "$@"
"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(script, encoding="utf-8")
    dest.chmod(dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def build_api_manager_companion_app(work_dir: Path, icns_path: Path | None) -> Path:
    """Create lightweight macOS wrapper bundle for the native API Manager app."""
    mgr_app = work_dir / f"{API_MANAGER_NAME}.app"
    if mgr_app.exists():
        shutil.rmtree(mgr_app)
    contents = mgr_app / "Contents"
    macos_dir = contents / "MacOS"
    res_dir = contents / "Resources"
    macos_dir.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)

    plist = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleDisplayName": API_MANAGER_NAME,
        "CFBundleExecutable": API_MANAGER_ICON_STEM,
        "CFBundleIconFile": f"{API_MANAGER_ICON_STEM}.icns",
        "CFBundleIdentifier": API_MANAGER_BUNDLE_ID,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": API_MANAGER_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
    }
    with (contents / "Info.plist").open("wb") as fh:
        plistlib.dump(plist, fh)
    if icns_path and icns_path.is_file():
        shutil.copy2(icns_path, res_dir / f"{API_MANAGER_ICON_STEM}.icns")

    launcher = macos_dir / API_MANAGER_ICON_STEM
    launcher.write_text(
        """#!/bin/bash
set -euo pipefail
SELF_DIR="$(cd "$(dirname "$0")" && pwd)"
SIBLING_APP="$(cd "$SELF_DIR/../../.." && pwd)/FS-Corporation.app/Contents/MacOS/FS-Corporation"
if [ -x "$SIBLING_APP" ]; then
  exec "$SIBLING_APP" api-manager "$@"
elif [ -x "/Applications/FS-Corporation.app/Contents/MacOS/FS-Corporation" ]; then
  exec "/Applications/FS-Corporation.app/Contents/MacOS/FS-Corporation" api-manager "$@"
else
  echo "Install FS-Corporation.app alongside API Manager.app in /Applications." >&2
  exit 1
fi
""",
        encoding="utf-8",
    )
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    if shutil.which("codesign"):
        subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(mgr_app)], check=True)
    return mgr_app


def _install_macos_deps(py_dir: Path, arch: str, work_dir: Path) -> None:
    py_bin = py_dir / "bin" / "python3"
    site_packages = py_dir / "lib" / "python3.12" / "site-packages"
    if arch == "arm64":
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        env.pop("VIRTUAL_ENV", None)
        env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
        subprocess.run(
            [
                str(py_bin),
                "-m",
                "pip",
                "install",
                "--no-warn-script-location",
                "--only-binary=:all:",
                *PYPROJECT_DEPENDENCIES,
            ],
            check=True,
            env=env,
        )
    else:
        # Cross-install x86_64 macOS wheels from arm64 host
        wheels_dir = work_dir / "macos-x64-wheels"
        wheels_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                str(py_bin),
                "-m",
                "pip",
                "download",
                "--dest",
                str(wheels_dir),
                "--platform",
                "macosx_11_0_x86_64",
                "--python-version",
                "3.12",
                "--implementation",
                "cp",
                "--only-binary=:all:",
                *PYPROJECT_DEPENDENCIES,
            ],
            check=True,
        )
        from packaging.build_windows import install_wheels_into_site_packages

        install_wheels_into_site_packages(wheels_dir, site_packages)


def build_app_bundle(work_dir: Path, arch: str = "arm64") -> Path:
    """Create a self-contained FS-Corporation.app bundle inside *work_dir*."""
    target = "macos-arm64" if arch == "arm64" else "macos-x64"
    app_bundle = work_dir / f"{APP_NAME}.app"
    if app_bundle.exists():
        shutil.rmtree(app_bundle)

    contents = app_bundle / "Contents"
    macos_dir = contents / "MacOS"
    res_dir = contents / "Resources"
    macos_dir.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)

    # 1. Info.plist
    plist = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleDisplayName": APP_NAME,
        "CFBundleExecutable": APP_NAME,
        "CFBundleIconFile": f"{APP_NAME}.icns",
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": APP_NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": __version__,
        "CFBundleVersion": __version__,
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
    }
    with (contents / "Info.plist").open("wb") as fh:
        plistlib.dump(plist, fh)

    # 2. Icons
    art = build_all_artwork(work_dir / "artwork")
    if "icns" in art:
        shutil.copy2(art["icns"], res_dir / f"{APP_NAME}.icns")

    # 3. Bundled standalone Python + deps
    py_archive = fetch_standalone_python(target)
    py_dir = extract_standalone_python(py_archive, res_dir)
    _install_macos_deps(py_dir, arch=arch, work_dir=work_dir)
    _prune_python_bloat(py_dir, is_windows=False)

    # 4. Application payload
    copy_app_payload(res_dir / "app")

    # 5. Executable launcher
    _write_macos_launcher(macos_dir / APP_NAME)

    # 6. Ad-hoc code sign for clean local Gatekeeper / dyld verification
    if shutil.which("codesign"):
        subprocess.run(
            ["codesign", "--force", "--deep", "--sign", "-", str(app_bundle)],
            check=True,
        )
    return app_bundle


def build_dmg(app_bundle: Path, api_manager_app: Path, out_dmg: Path, work_dir: Path) -> Path:
    """Create a compressed macOS .dmg with FS-Corporation.app, API Manager.app, and /Applications symlink."""
    dmg_stage = work_dir / "dmg-stage"
    if dmg_stage.exists():
        shutil.rmtree(dmg_stage)
    dmg_stage.mkdir(parents=True, exist_ok=True)

    shutil.copytree(app_bundle, dmg_stage / f"{APP_NAME}.app", symlinks=True)
    shutil.copytree(api_manager_app, dmg_stage / f"{API_MANAGER_NAME}.app", symlinks=True)
    os.symlink("/Applications", dmg_stage / "Applications")

    install_txt = f"""FS-Corporation {__version__} for macOS
========================================

Install:
  1. Drag "FS-Corporation.app" and "API Manager.app" into "Applications".
  2. Launch FS-Corporation from Applications (if macOS reports an
     unidentified developer on a locally signed build, Control-click
     the app and choose Open).
  3. Launch "API Manager" (emerald & gold key icon) anytime to add API keys,
     switch models / thinking levels, and auto-assign roles.

What happens on launch:
  - Starts the local loopback control service on http://127.0.0.1:8000
  - Opens the CEO Desk (with Interactive HQ World & Sprite Studio)
    in your default browser.
  - Stores your SQLite database and owner recovery token safely in:
      ~/Library/Application Support/FS-Corporation/
  - Use the "Copy Owner Token" button in the FS-Corporation control
    window to authenticate the CEO Desk.

Offline & Safe by Default:
  - Zero external credentials or cloud billing are active on install.
  - Live GitHub, model APIs, feeds, and Web Push stay fail-closed
    until explicitly configured by the owner.
"""
    (dmg_stage / "INSTALL.txt").write_text(install_txt, encoding="utf-8")

    out_dmg.parent.mkdir(parents=True, exist_ok=True)
    if out_dmg.exists():
        out_dmg.unlink()

    subprocess.run(
        [
            "hdiutil",
            "create",
            "-volname",
            f"FS-Corporation {__version__}",
            "-srcfolder",
            str(dmg_stage),
            "-ov",
            "-format",
            "UDZO",
            "-imagekey",
            "zlib-level=9",
            str(out_dmg),
        ],
        check=True,
    )
    return out_dmg


def build_pkg(app_bundle: Path, api_manager_app: Path, out_pkg: Path, work_dir: Path, arch: str = "arm64") -> Path:
    """Create a native macOS Installer .pkg installing FS-Corporation.app, API Manager.app, and CLIs."""
    pkg_root = work_dir / "pkg-root"
    if pkg_root.exists():
        shutil.rmtree(pkg_root)
    (pkg_root / "Applications").mkdir(parents=True, exist_ok=True)
    (pkg_root / "usr" / "local" / "bin").mkdir(parents=True, exist_ok=True)

    shutil.copytree(app_bundle, pkg_root / "Applications" / f"{APP_NAME}.app", symlinks=True)
    shutil.copytree(api_manager_app, pkg_root / "Applications" / f"{API_MANAGER_NAME}.app", symlinks=True)
    _write_cli_wrapper(pkg_root / "usr" / "local" / "bin" / "fs-corporation")
    _write_cli_wrapper(pkg_root / "usr" / "local" / "bin" / "fs-corporation-api-manager", extra_args="api-manager")

    component_pkg = work_dir / "FS-Corporation-component.pkg"
    if component_pkg.exists():
        component_pkg.unlink()

    # Disable bundle relocation so macOS Installer always places FS-Corporation.app in /Applications
    comp_plist = work_dir / "component.plist"
    subprocess.run(["pkgbuild", "--analyze", "--root", str(pkg_root), str(comp_plist)], check=True)
    with comp_plist.open("rb") as fh:
        entries = plistlib.load(fh)
    for entry in entries:
        entry["BundleIsRelocatable"] = False
    with comp_plist.open("wb") as fh:
        plistlib.dump(entries, fh)

    subprocess.run(
        [
            "pkgbuild",
            "--root",
            str(pkg_root),
            "--component-plist",
            str(comp_plist),
            "--identifier",
            BUNDLE_ID,
            "--version",
            __version__,
            "--install-location",
            "/",
            str(component_pkg),
        ],
        check=True,
    )

    res_dir = work_dir / "pkg-resources"
    res_dir.mkdir(parents=True, exist_ok=True)
    (res_dir / "welcome.html").write_text(
        f"""<!DOCTYPE html>
<html><body style="font-family: -apple-system, Helvetica, sans-serif; color: #111827; padding: 12px;">
<h2>FS-Corporation {__version__}</h2>
<p>This installer installs the self-contained <strong>FS-Corporation</strong> desktop control plane
and Interactive Corporate Headquarters World into <code>/Applications/FS-Corporation.app</code>
along with the <code>fs-corporation</code> CLI in <code>/usr/local/bin/fs-corporation</code>.</p>
<ul>
  <li>Self-contained Python 3.12 runtime (no system Python required)</li>
  <li>Interactive Isometric &amp; 2D HQ World, Layered Sprites, Architect Mode &amp; Sprite Studio</li>
  <li>Loopback-only security by default (<code>127.0.0.1</code>)</li>
  <li>User data stored safely in <code>~/Library/Application Support/FS-Corporation</code></li>
</ul>
</body></html>
""",
        encoding="utf-8",
    )
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    (res_dir / "license.txt").write_text(notices, encoding="utf-8")
    (res_dir / "conclusion.html").write_text(
        f"""<!DOCTYPE html>
<html><body style="font-family: -apple-system, Helvetica, sans-serif; color: #111827; padding: 12px;">
<h2>Installation Complete</h2>
<p>Open <strong>FS-Corporation</strong> from <code>/Applications</code> or run <code>fs-corporation</code>
in Terminal to launch the local CEO Desk on <code>http://127.0.0.1:8000/desk</code>.</p>
<p>Your SQLite database and owner recovery token are initialized on first run inside
<code>~/Library/Application Support/FS-Corporation</code>.</p>
</body></html>
""",
        encoding="utf-8",
    )

    dist_xml = work_dir / "distribution.xml"
    dist_xml.write_text(
        f"""<?xml version="1.0" encoding="utf-8"?>
<installer-gui-script minSpecVersion="2">
  <title>FS-Corporation {__version__}</title>
  <organization>{BUNDLE_ID}</organization>
  <domains enable_anywhere="false" enable_currentUserHome="false" enable_localSystem="true"/>
  <welcome file="welcome.html" mime-type="text/html"/>
  <license file="license.txt" mime-type="text/plain"/>
  <conclusion file="conclusion.html" mime-type="text/html"/>
  <options customize="never" require-scripts="false" hostArchitectures="{'arm64' if arch == 'arm64' else 'x86_64'}"/>
  <choices-outline>
    <line choice="default">
      <line choice="{BUNDLE_ID}"/>
    </line>
  </choices-outline>
  <choice id="default"/>
  <choice id="{BUNDLE_ID}" visible="false">
    <pkg-ref id="{BUNDLE_ID}"/>
  </choice>
  <pkg-ref id="{BUNDLE_ID}" version="{__version__}" onConclusion="none">{component_pkg.name}</pkg-ref>
</installer-gui-script>
""",
        encoding="utf-8",
    )

    out_pkg.parent.mkdir(parents=True, exist_ok=True)
    if out_pkg.exists():
        out_pkg.unlink()

    subprocess.run(
        [
            "productbuild",
            "--distribution",
            str(dist_xml),
            "--resources",
            str(res_dir),
            "--package-path",
            str(work_dir),
            str(out_pkg),
        ],
        check=True,
    )
    return out_pkg


def build_macos_installers(out_dir: Path = OUTPUT_DIR, arch: str = "arm64") -> dict[str, Path]:
    with tempfile.TemporaryDirectory(prefix="fs-corp-macos-") as td:
        work_dir = Path(td)
        app_bundle = build_app_bundle(work_dir, arch=arch)
        api_icns = work_dir / "artwork" / f"{API_MANAGER_ICON_STEM}.icns"
        api_mgr_app = build_api_manager_companion_app(work_dir, api_icns if api_icns.is_file() else None)
        dmg_path = build_dmg(app_bundle, api_mgr_app, out_dir / f"{APP_NAME}-{__version__}-macOS-{arch}.dmg", work_dir)
        pkg_path = build_pkg(app_bundle, api_mgr_app, out_dir / f"{APP_NAME}-{__version__}-macOS-{arch}.pkg", work_dir, arch=arch)
        return {"dmg": dmg_path, "pkg": pkg_path}


if __name__ == "__main__":
    results = build_macos_installers()
    for kind, path in results.items():
        print(f"Built macOS {kind}: {path} ({path.stat().st_size:,} bytes)")
