"""Unified builder for macOS (.dmg, .pkg) and Windows (.exe, .zip) FS-Corporation installers."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from company import __version__
from packaging import OUTPUT_DIR, ROOT, sha256_file
from packaging.build_macos import build_macos_installers
from packaging.build_windows import build_windows_installers


def ensure_companion_built() -> None:
    comp_dir = ROOT / "companion"
    dist_index = comp_dir / "dist" / "index.html"
    if dist_index.is_file():
        return
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("companion/dist/index.html missing and npm is not on PATH.")
    subprocess.run([npm, "run", "build"], cwd=str(comp_dir), check=True)


def write_checksums(out_dir: Path) -> Path:
    manifest = out_dir / "SHA256SUMS.txt"
    artifacts = sorted(
        p for p in out_dir.iterdir()
        if p.is_file() and p.suffix in {".dmg", ".pkg", ".exe", ".zip"}
    )
    lines = [f"{sha256_file(p)}  {p.name}\n" for p in artifacts]
    manifest.write_text("".join(lines), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build macOS and Windows installers for FS-Corporation")
    parser.add_argument("--macos", action="store_true", help="Build macOS .dmg and .pkg installers")
    parser.add_argument("--windows", action="store_true", help="Build Windows x64 Setup.exe and Portable .zip")
    parser.add_argument("--macos-arch", default="arm64", choices=("arm64", "x64"), help="macOS architecture (default arm64)")
    parser.add_argument("--out-dir", default=str(OUTPUT_DIR), help="Output directory (default dist/installers)")
    args = parser.parse_args(argv)

    build_mac = args.macos or (not args.macos and not args.windows)
    build_win = args.windows or (not args.macos and not args.windows)
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    ensure_companion_built()

    built: list[Path] = []
    if build_mac:
        print(f"==> Building macOS ({args.macos_arch}) installers for FS-Corporation {__version__}...", flush=True)
        mac_res = build_macos_installers(out_dir=out_dir, arch=args.macos_arch)
        built.extend(mac_res.values())
    if build_win:
        print(f"==> Building Windows (x64) installers for FS-Corporation {__version__}...", flush=True)
        win_res = build_windows_installers(out_dir=out_dir)
        built.extend(win_res.values())

    manifest = write_checksums(out_dir)
    print("\n==> Built installer artifacts:", flush=True)
    for p in sorted(built, key=lambda x: x.name):
        size_mb = p.stat().st_size / (1024 * 1024)
        print(f"  {p.name:<52} {size_mb:6.2f} MB  sha256={sha256_file(p)[:16]}...", flush=True)
    print(f"  Manifest: {manifest}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
