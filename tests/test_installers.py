"""Tests for cross-platform desktop launcher, arbitrary-cwd migrations, and installer builders."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.request
import zipfile
from pathlib import Path

from company import __version__
from company.desktop_launcher import ManagedServer, default_data_dir, main as launcher_main, select_port
from company.migrate import HEAD_REVISION, ensure_migrations
from packaging.build_icons import (
    build_all_artwork,
    build_ico,
    encode_png,
    render_api_manager_icon_rgba,
    render_app_icon_rgba,
    render_nsis_banner_bmp,
)
from packaging.build_macos import API_MANAGER_ICON_STEM, API_MANAGER_NAME, APP_NAME
from packaging.build_windows import (
    NSI_SCRIPT,
    _verify_windows_site_packages,
    install_wheels_into_site_packages,
)


class InstallerPackagingTests(unittest.TestCase):
    def test_ensure_migrations_works_from_arbitrary_cwd(self):
        old_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "sub dir" / "company.db"
            db_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.chdir(td)
                rev = ensure_migrations(str(db_path))
            finally:
                os.chdir(old_cwd)
            self.assertEqual(rev, HEAD_REVISION)
            self.assertTrue(db_path.is_file())

    def test_default_data_dir_per_platform(self):
        self.assertEqual(
            default_data_dir("darwin", {}),
            Path.home() / "Library" / "Application Support" / "FS-Corporation",
        )
        self.assertEqual(
            default_data_dir("win32", {"LOCALAPPDATA": "/tmp/LocalAppData"}),
            Path("/tmp/LocalAppData") / "FS-Corporation",
        )
        self.assertEqual(
            default_data_dir("linux", {"XDG_DATA_HOME": "/tmp/xdg"}),
            Path("/tmp/xdg") / "fs-corporation",
        )
        self.assertEqual(
            default_data_dir("darwin", {"FS_CORP_DATA_DIR": "/tmp/custom-fs-corp"}),
            Path("/tmp/custom-fs-corp"),
        )

    def test_launcher_refuses_non_loopback_without_allow_remote(self):
        with self.assertRaises(SystemExit) as ctx:
            launcher_main(["--host", "0.0.0.0", "--no-gui", "--no-browser"])
        self.assertIn("--allow-remote", str(ctx.exception))

    def test_managed_server_starts_serves_health_and_stops_cleanly(self):
        port, reused = select_port("127.0.0.1", 18791)
        self.assertFalse(reused)
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "data"
            srv = ManagedServer(host="127.0.0.1", port=port, data_dir=data_dir)
            try:
                health = srv.start(timeout=15.0)
                self.assertTrue(health["ok"])
                self.assertEqual(health["version"], __version__)
                self.assertTrue((data_dir / "owner.token").is_file())
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/desk", timeout=3) as resp:
                    html = resp.read().decode("utf-8")
                    self.assertEqual(resp.status, 200)
                    self.assertIn("/static/hq/world-engine.js", html)
                # select_port recognizes the already-running instance
                same_port, running = select_port("127.0.0.1", port)
                self.assertEqual(same_port, port)
                self.assertTrue(running)
            finally:
                srv.stop()

    def test_icon_and_nsis_bitmap_generation(self):
        app_rgba = render_app_icon_rgba(32)
        mgr_rgba = render_api_manager_icon_rgba(32)
        self.assertNotEqual(bytes(app_rgba), bytes(mgr_rgba))
        png = encode_png(32, 32, app_rgba)
        mgr_png = encode_png(32, 32, mgr_rgba)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(mgr_png.startswith(b"\x89PNG\r\n\x1a\n"))
        bmp = render_nsis_banner_bmp(150, 57, vertical=False)
        self.assertTrue(bmp.startswith(b"BM"))
        with tempfile.TemporaryDirectory() as td:
            ico = build_ico(Path(td) / "app.ico", sizes=(16, 32))
            data = ico.read_bytes()
            self.assertEqual(data[:6], b"\x00\x00\x01\x00\x02\x00")
            art = build_all_artwork(Path(td) / "art")
            self.assertTrue(art["ico"].is_file())
            self.assertTrue(art["api_manager_ico"].is_file())
            self.assertEqual(art["api_manager_ico"].name, "API-Manager.ico")
            self.assertNotEqual(art["ico"].read_bytes(), art["api_manager_ico"].read_bytes())
            if "icns" in art:
                self.assertIn("api_manager_icns", art)
                self.assertEqual(art["api_manager_icns"].name, "API-Manager.icns")
                self.assertNotEqual(art["icns"].read_bytes(), art["api_manager_icns"].read_bytes())
        self.assertEqual(API_MANAGER_NAME, "API Manager")
        self.assertNotEqual(API_MANAGER_NAME, APP_NAME)
        self.assertEqual(API_MANAGER_ICON_STEM, "API-Manager")

    def test_windows_wheel_unpack_and_posix_leak_rejection(self):
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            wheels = tdp / "wheels"
            site = tdp / "site-packages"
            wheels.mkdir()
            whl = wheels / "demo-1.0.0-cp312-cp312-win_amd64.whl"
            with zipfile.ZipFile(whl, "w") as zf:
                zf.writestr("demo/__init__.py", "VALUE = 1\n")
                zf.writestr("demo-1.0.0.data/purelib/extra_mod.py", "EXTRA = 2\n")
                zf.writestr("pydantic_core/_pydantic_core.cp312-win_amd64.pyd", b"MZ")
                zf.writestr("cryptography/hazmat/bindings/_rust.pyd", b"MZ")
                zf.writestr("_cffi_backend.cp312-win_amd64.pyd", b"MZ")
            count = install_wheels_into_site_packages(wheels, site)
            self.assertEqual(count, 1)
            self.assertTrue((site / "demo" / "__init__.py").is_file())
            self.assertTrue((site / "extra_mod.py").is_file())
            _verify_windows_site_packages(site)

            # Injecting a POSIX .so must fail closed
            (site / "bad.so").write_bytes(b"\x7fELF")
            with self.assertRaises(RuntimeError):
                _verify_windows_site_packages(site)

    def test_nsis_script_contract(self):
        text = NSI_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("RequestExecutionLevel user", text)
        self.assertIn("Launch-FS-Corporation.vbs", text)
        self.assertIn("Launch-API-Manager.vbs", text)
        self.assertIn("API-Manager.ico", text)
        self.assertIn("API Manager.lnk", text)
        self.assertIn("Uninstall.exe", text)
        self.assertIn('!include "MUI2.nsh"', text)
        self.assertIn('!include "WinMessages.nsh"', text)


if __name__ == "__main__":
    unittest.main()
