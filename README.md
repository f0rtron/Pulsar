# Pulsar

**capture the signal**

A premium desktop GUI for [yt-dlp](https://github.com/yt-dlp/yt-dlp) - download YouTube videos, playlists, and audio with a clean, minimal interface. Built with Python and PyQt6.

![Platform](https://img.shields.io/badge/platform-Windows-blue)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Features

- Download single videos, playlists, and Shorts
- Format selector: Best Quality, 1080p / 720p / 480p / 360p MP4, MP3 at 320 / 192 / 128 kbps
- Thumbnail preview and video duration fetched before download
- Per-row speed sparkline graph
- Concurrent download control (1 to 4 simultaneous)
- Subtitle download toggle (English SRT/VTT)
- Clipboard watcher — auto-fills URL field when a YouTube link is copied
- System tray support — minimize to tray, notification on completion
- Queue persistence — unfinished downloads resume on next launch
- Open output folder directly from a completed row
- Portable .exe build with bundled ffmpeg (no installation required on target PC)

---

## Requirements

```
Python 3.10+
PyQt6
yt-dlp
imageio-ffmpeg  (optional — for ffmpeg detection)
ffmpeg + ffprobe (required for merging video/audio and MP3 export)
```

---

## Installation

```bash
git clone https://github.com/f0rtron/Pulsar.git
cd pulsar
pip install PyQt6 yt-dlp imageio-ffmpeg
```

Then install ffmpeg (required for Best Quality downloads and MP3 export):

```powershell
winget install Gyan.FFmpeg
```

Or download manually from [gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/) and add the `bin` folder to your PATH.

---

## Usage

```bash
python pulsar.py
```

1. Paste a YouTube URL into the input field (or just copy one — it auto-fills)
2. Choose your format and output folder
3. Press Download

---

## Building a Portable EXE

The included `build.py` script downloads ffmpeg binaries and packages everything into a single `.exe` that works on any Windows PC with no installs needed.

**Steps:**

1. Install PyInstaller:
   ```powershell
   pip install pyinstaller
   ```

2. (Optional) Place your `icon.ico` next to `build.py`

3. Run the build:
   ```powershell
   python build.py
   ```

4. Find the finished exe at `dist/Pulsar.exe`

The build script automatically downloads `ffmpeg.exe` and `ffprobe.exe` (~14 MB) from gyan.dev and bundles them inside the exe. The final file is around 80-100 MB.

---

## ffmpeg Detection

Pulsar resolves ffmpeg in this order:

1. Bundled binaries inside the portable exe (when running as .exe)
2. `FFMPEG_HOME` environment variable
3. `where.exe ffmpeg` / `which ffmpeg` (handles WinGet and Scoop installs)
4. `shutil.which` fallback
5. Common install locations (`C:\ffmpeg\bin`, Scoop, WinGet Links)
6. Manual path override field in the app footer

If ffmpeg is not found automatically, a path input appears at the bottom of the window. Paste the folder containing `ffmpeg.exe` and `ffprobe.exe` and press Apply.

---

## Project Structure

```
pulsar/
├── pulsar.py       Main application
├── build.py        Portable exe builder
├── icon.ico        App icon (add your own)
└── README.md
```

---

## Stack

- [PyQt6](https://pypi.org/project/PyQt6/) for the UI
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) for downloading
- [PyInstaller](https://pyinstaller.org/) for packaging
- [ffmpeg](https://ffmpeg.org/) for video/audio processing

---

## License

MIT
