#!/usr/bin/env python3
"""
build.py  —  One-click portable exe builder for Pulsar
───────────────────────────────────────────────────────
Run this on Windows:
    python build.py

What it does:
  1. Downloads ffmpeg-essentials (ffmpeg.exe + ffprobe.exe) from gyan.dev
  2. Extracts only the two binaries into ./bundled_ffmpeg/
  3. Calls PyInstaller to produce a single portable .exe
  4. The .exe works on any Windows PC — no installs needed

Requirements (run once):
    pip install pyinstaller requests
"""

import os
import sys
import zipfile
import shutil
import subprocess
import urllib.request
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────────────

FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
BUNDLE_DIR = Path("bundled_ffmpeg")
DIST_DIR   = Path("dist")
APP_NAME   = "Pulsar"

# ── Helpers ───────────────────────────────────────────────────────────────────

def log(msg: str): print(f"  {msg}")


def download_ffmpeg():
    zip_path = Path("ffmpeg_download.zip")
    if (BUNDLE_DIR / "ffmpeg.exe").exists() and (BUNDLE_DIR / "ffprobe.exe").exists():
        log("ffmpeg binaries already present — skipping download")
        return

    log("Downloading ffmpeg-essentials (~55 MB)…")
    BUNDLE_DIR.mkdir(exist_ok=True)

    def _progress(count, block, total):
        done = count * block
        pct  = min(done / total * 100, 100) if total > 0 else 0
        bar  = "=" * int(pct / 5) + "-" * (20 - int(pct / 5))
        print(f"\r  [{bar}] {pct:.0f}%  ({done // 1_000_000} MB)",
              end="", flush=True)

    try:
        urllib.request.urlretrieve(FFMPEG_URL, zip_path, reporthook=_progress)
        print()
    except Exception as e:
        print()
        log(f"Download failed: {e}")
        log("Please download manually from https://www.gyan.dev/ffmpeg/builds/")
        log(f"and place ffmpeg.exe + ffprobe.exe in ./{BUNDLE_DIR}/")
        sys.exit(1)

    log("Extracting ffmpeg.exe and ffprobe.exe…")
    with zipfile.ZipFile(zip_path, "r") as z:
        for member in z.namelist():
            fname = Path(member).name
            if fname in ("ffmpeg.exe", "ffprobe.exe"):
                data = z.read(member)
                (BUNDLE_DIR / fname).write_bytes(data)
                log(f"  extracted  {fname}  ({len(data) // 1_000_000:.1f} MB)")

    zip_path.unlink()
    log("ffmpeg binaries ready")


def build_exe():
    ff_exe  = str((BUNDLE_DIR / "ffmpeg.exe").resolve())
    fp_exe  = str((BUNDLE_DIR / "ffprobe.exe").resolve())
    app_src = str(Path("pulsar.py").resolve())

    if not Path(ff_exe).exists():
        log("ERROR: bundled_ffmpeg/ffmpeg.exe not found")
        sys.exit(1)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        f"--name={APP_NAME}",
        f"--add-binary={ff_exe};bundled_ffmpeg",
        "--hidden-import=yt_dlp",
        "--hidden-import=yt_dlp.extractor",
        "--hidden-import=yt_dlp.extractor.lazy_extractors",
        "--collect-all=yt_dlp",
    ]

    if Path(fp_exe).exists():
        cmd.append(f"--add-binary={fp_exe};bundled_ffmpeg")

    cmd.append(app_src)

    # Fix #2 — only add --icon if icon.ico actually exists
    icon_path = Path("icon.ico")
    if icon_path.exists():
        cmd.append(f"--icon={icon_path}")
        log(f"Using icon: {icon_path}")
    else:
        log("icon.ico not found — building without custom icon (add icon.ico to use one)")

    log("Running PyInstaller…")
    log(f"  {' '.join(cmd[:6])} …")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        log("PyInstaller failed - check output above")
        sys.exit(1)

    exe_path = DIST_DIR / f"{APP_NAME}.exe"
    if exe_path.exists():
        size_mb = exe_path.stat().st_size / 1_000_000
        log(f"\n[OK]  Built:  {exe_path}  ({size_mb:.1f} MB)")
        log("   Copy this single file to any Windows PC - no installs needed.")
    else:
        log("Build finished but exe not found - check PyInstaller output")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    # Fix #1 — was printing "YTDLP Studio" here
    print(f"\n== {APP_NAME}  --  Portable EXE Builder ==\n")

    if sys.platform != "win32":
        log("WARNING: This builds a Windows exe.")
        log("Cross-compilation is possible but not configured here.")
        log("Run this script on Windows for best results.\n")

    try:
        import PyInstaller
        log(f"PyInstaller {PyInstaller.__version__} found")
    except ImportError:
        log("PyInstaller not found - installing...")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)

    if not Path("pulsar.py").exists():
        log("ERROR: pulsar.py not found in current directory")
        sys.exit(1)

    download_ffmpeg()
    build_exe()
    print()


if __name__ == "__main__":
    main()