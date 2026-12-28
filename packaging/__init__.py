"""Cross-platform installer packaging helpers for FS-Corporation."""
from __future__ import annotations

import hashlib
import shutil
import tarfile
import urllib.request
from pathlib import Path

from company import __version__

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / ".local" / "installer-cache"
OUTPUT_DIR = ROOT / "dist" / "installers"

PBS_TAG = "20261215"
PBS_PY_VER = "3.12.16"
PBS_BASE_URL = f"https://github.com/astral-sh/python-build-standalone/releases/download/{PBS_TAG}"

PBS_ASSETS = {
    "macos-arm64": f"cpython-{PBS_PY_VER}+{PBS_TAG}-aarch64-apple-darwin-install_only_stripped.tar.gz",
    "macos-x64": f"cpython-{PBS_PY_VER}+{PBS_TAG}-x86_64-apple-darwin-install_only_stripped.tar.gz",
    "windows-x64": f"cpython-{PBS_PY_VER}+{PBS_TAG}-x86_64-pc-windows-msvc-install_only_stripped.tar.gz",
}

PYPROJECT_DEPENDENCIES = [
    "fastapi>=0.115.0",
    "uvicorn>=0.32.0",
    "alembic>=1.14.0",
    "httpx>=0.27.0",
    "PyJWT[crypto]>=2.8.0",
    "pywebpush>=2.0.0",
    "segno>=1.6.0",
]

APP_INCLUDE_DIRS = [
    "alembic",
    "assets",
    "company",
    "config",
    "examples",
    "fixtures",
    "prompts",
    "templates",
]

APP_INCLUDE_FILES = [
    "alembic.ini",
    "pyproject.toml",
    "README.md",
    "THIRD_PARTY_NOTICES.md",
    "START_HERE.md",
]

SKIP_NAMES = {
    "__pycache__",
    ".DS_Store",
    ".git",
    ".venv",
    ".local",
    "node_modules",
    "owner-live.checklist.json",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": f"fs-corporation-builder/{__version__}"})
    with urllib.request.urlopen(req, timeout=180) as resp, tmp.open("wb") as out:
        shutil.copyfileobj(resp, out, length=1024 * 1024)
    tmp.replace(dest)
    return dest


def fetch_pbs_checksums(cache_dir: Path = CACHE_DIR) -> dict[str, str]:
    sums_path = cache_dir / f"SHA256SUMS-{PBS_TAG}.txt"
    if not sums_path.exists():
        _download(f"{PBS_BASE_URL}/SHA256SUMS", sums_path)
    mapping: dict[str, str] = {}
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2:
            mapping[parts[1].lstrip("*")] = parts[0].lower()
    return mapping


def fetch_standalone_python(target: str, cache_dir: Path = CACHE_DIR) -> Path:
    """Download and SHA-256 verify Astral python-build-standalone archive for *target*."""
    if target not in PBS_ASSETS:
        raise ValueError(f"Unknown standalone Python target: {target}")
    filename = PBS_ASSETS[target]
    dest = cache_dir / filename
    checksums = fetch_pbs_checksums(cache_dir)
    expected = checksums.get(filename)
    if not expected:
        raise RuntimeError(f"No SHA-256 checksum published for {filename}")
    if dest.exists() and sha256_file(dest) == expected:
        return dest
    url = f"{PBS_BASE_URL}/{filename.replace('+', '%2B')}"
    _download(url, dest)
    actual = sha256_file(dest)
    if actual != expected:
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"SHA-256 mismatch for {filename}: expected {expected}, got {actual}")
    return dest


def extract_standalone_python(archive: Path, dest_dir: Path) -> Path:
    """Extract a python-build-standalone tarball cleanly into *dest_dir* (returns dest_dir/'python')."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:gz") as tf:
        tf.extractall(dest_dir, filter="tar")
    py_dir = dest_dir / "python"
    if not py_dir.is_dir():
        raise RuntimeError(f"Expected extracted 'python' directory in {dest_dir}")
    return py_dir


def copy_app_payload(dest_app_dir: Path) -> None:
    """Copy the clean runtime FS-Corporation application files (never secrets, DBs, or dev caches)."""
    dest_app_dir.mkdir(parents=True, exist_ok=True)

    def _ignore(_src: str, names: list[str]) -> set[str]:
        ignored: set[str] = set()
        for name in names:
            if name in SKIP_NAMES or name.endswith((".pyc", ".pyo", ".db", ".db-shm", ".db-wal")):
                ignored.add(name)
            elif name.startswith(".env") and name != ".env.example":
                ignored.add(name)
        return ignored

    for rel in APP_INCLUDE_DIRS:
        src = ROOT / rel
        if src.is_dir():
            shutil.copytree(src, dest_app_dir / rel, ignore=_ignore, dirs_exist_ok=True)

    for rel in APP_INCLUDE_FILES:
        src = ROOT / rel
        if src.is_file():
            shutil.copy2(src, dest_app_dir / rel)

    comp_dist = ROOT / "companion" / "dist"
    if comp_dist.is_dir():
        shutil.copytree(comp_dist, dest_app_dir / "companion" / "dist", ignore=_ignore, dirs_exist_ok=True)
