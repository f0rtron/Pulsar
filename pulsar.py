#!/usr/bin/env python3
"""
Pulsar  —  capture the signal
pip install PyQt6 yt-dlp imageio-ffmpeg
"""

import sys, os, json, shutil, subprocess, urllib.request
from pathlib import Path
from collections import deque
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QFrame, QScrollArea,
    QProgressBar, QFileDialog, QCheckBox, QSystemTrayIcon, QMenu,
    QSizePolicy
)
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QPropertyAnimation, QPoint,
    QEasingCurve, QTimer, QPointF, QRectF, QObject
)
from PyQt6.QtGui import (
    QFontMetrics, QColor, QPainter, QBrush, QPen, QPainterPath,
    QLinearGradient, QCursor, QPalette, QPixmap, QIcon, QAction
)

try:
    import yt_dlp
except ImportError:
    print("pip install yt-dlp"); sys.exit(1)


# ── App data ──────────────────────────────────────────────────────────────────

APP_DATA   = Path.home() / ".pulsar"
APP_DATA.mkdir(exist_ok=True)
QUEUE_FILE = APP_DATA / "queue.json"


# ── ffmpeg resolution ─────────────────────────────────────────────────────────

def _meipass_ffmpeg() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        p = Path(base) / "bundled_ffmpeg"
        if os.path.isfile(p / "ffmpeg.exe") or os.path.isfile(p / "ffmpeg"):
            return str(p)
    return ""

def _local_bundled_ffmpeg() -> str:
    for folder in [
        Path(__file__).resolve().parent / "bundled_ffmpeg",
        Path("bundled_ffmpeg").resolve(),
    ]:
        if (folder / "ffmpeg.exe").is_file() or (folder / "ffmpeg").is_file():
            return str(folder)
    return ""

def _where(name: str) -> str:
    try:
        cmd = ["where.exe", name] if sys.platform == "win32" else ["which", name]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=6)
        if r.returncode == 0:
            return r.stdout.strip().splitlines()[0].strip()
    except Exception:
        pass
    return ""

def _resolve_ffmpeg():
    # 1. Local bundled folder next to script
    local_b = _local_bundled_ffmpeg()
    if local_b:
        return local_b, "bundled"

    # 2. PATH via where.exe / which / shutil.which
    ff = _where("ffmpeg") or shutil.which("ffmpeg")
    if ff:
        return str(Path(ff).parent), "PATH"

    # 3. Common install locations
    for folder in [
        r"C:\ffmpeg\bin", r"C:\Program Files\ffmpeg\bin",
        str(Path.home() / "ffmpeg" / "bin"),
        str(Path.home() / "scoop" / "apps" / "ffmpeg" / "current" / "bin"),
        str(Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Links"),
    ]:
        p = Path(folder)
        if (p / "ffmpeg.exe").is_file() or (p / "ffmpeg").is_file():
            return str(p), "local"

    # 4. imageio-ffmpeg package
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe, "imageio-ffmpeg"
    except Exception:
        pass

    return None, None

_bundled = _meipass_ffmpeg()
_env_dir = os.environ.get("FFMPEG_HOME", "").strip()
if _bundled:
    FFMPEG_DIR, FFMPEG_SRC = _bundled, "bundled"
elif _env_dir and (os.path.isdir(_env_dir) or os.path.isfile(_env_dir)):
    FFMPEG_DIR, FFMPEG_SRC = _env_dir, "FFMPEG_HOME"
else:
    FFMPEG_DIR, FFMPEG_SRC = _resolve_ffmpeg()


# ── Palette ───────────────────────────────────────────────────────────────────

BG      = "#070709"
PANEL   = "#0d0d11"
ROW     = "#0f0f14"
ROW_H   = "#141419"
LINE    = "#1c1c24"
LINE2   = "#242430"
CYAN    = "#00e5ff"
CYAN_D  = "#00b8cc"
SUCCESS = "#22c55e"
ERROR   = "#ef4444"
WARN    = "#f59e0b"
TEXT    = "#ededf4"
TEXT2   = "#7a7a96"
MUTED   = "#3e3e52"
WHITE   = "#ffffff"


# ── Stylesheet ────────────────────────────────────────────────────────────────

SS = f"""
QWidget {{
    background: {BG}; color: {TEXT};
    font-family: 'Segoe UI Variable','Segoe UI','SF Pro Text','Helvetica Neue',sans-serif;
    font-size: 12px; border: none; outline: none;
}}
QMainWindow {{ background: {BG}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 4px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {MUTED}; border-radius: 2px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {TEXT2}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QLineEdit {{
    background: {PANEL}; border: 1px solid {LINE2}; border-radius: 6px;
    padding: 0 14px; color: {TEXT}; font-size: 13px;
    selection-background-color: {CYAN}44;
}}
QLineEdit:focus {{ border-color: {CYAN}; background: #0f0f16; }}
QLineEdit[readOnly="true"] {{ color: {TEXT2}; font-family: 'Cascadia Code','Consolas',monospace; font-size: 11px; }}
QPushButton {{
    background: {PANEL}; border: 1px solid {LINE2}; border-radius: 6px;
    color: {TEXT2}; font-size: 12px; padding: 0 16px;
}}
QPushButton:hover {{ background: {ROW_H}; border-color: {MUTED}; color: {TEXT}; }}
QPushButton:pressed {{ background: {ROW}; }}
QCheckBox {{ color: {TEXT2}; font-size: 11px; spacing: 6px; }}
QCheckBox::indicator {{
    width: 14px; height: 14px;
    border: 1px solid {LINE2}; border-radius: 3px; background: {PANEL};
}}
QCheckBox::indicator:checked {{ background: {CYAN}; border-color: {CYAN}; image: none; }}
QCheckBox::indicator:hover {{ border-color: {MUTED}; }}
QProgressBar {{ background: {LINE}; border: none; border-radius: 2px; }}
QProgressBar::chunk {{ border-radius: 2px; background: {CYAN}; }}
QLabel {{ background: transparent; }}
QFrame {{ background: transparent; }}
QToolTip {{
    background: #1a1a22; color: {TEXT}; border: 1px solid {LINE2};
    border-radius: 5px; padding: 5px 9px; font-size: 11px;
}}
QMenu {{
    background: #16161e; border: 1px solid {LINE2}; border-radius: 8px;
    padding: 4px; color: {TEXT}; font-size: 12px;
}}
QMenu::item {{ padding: 7px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: {CYAN}18; color: {TEXT}; }}
QMenu::separator {{ height: 1px; background: {LINE2}; margin: 4px 8px; }}
"""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _spd(s):
    if not s: return ""
    return f"{s/1e6:.1f} MB/s" if s > 1e6 else f"{s/1e3:.0f} KB/s"

def _eta(e):
    if not e: return ""
    return (f"{e//3600}h {(e%3600)//60}m" if e >= 3600
            else f"{e//60}m {e%60}s" if e >= 60 else f"{e}s")

def _dur(secs):
    if not secs: return ""
    h, m, s = int(secs) // 3600, (int(secs) % 3600) // 60, int(secs) % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

def _shorten_url(url):
    try:
        from urllib.parse import urlparse
        p = urlparse(url)
        host = p.netloc.replace("www.", "")
        q = ("?" + p.query[:24] + "…") if p.query else ""
        return host + q
    except Exception:
        return url[:40]

def _open_path(path: str):
    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.run(["open", path])
        else:
            subprocess.run(["xdg-open", path])
    except Exception:
        pass

def _is_yt_url(text: str) -> bool:
    """Check if the text is a valid YouTube or video URL."""
    text = text.strip()
    if not text:
        return False
    yt_patterns = [
        "youtube.com/watch", "youtu.be/", "youtube.com/playlist",
        "youtube.com/shorts", "youtube.com/live", "youtube.com/@",
        "youtube.com/channel/", "youtube.com/c/", "youtube.com/v/",
        "youtube.com/embed/", "music.youtube.com", "m.youtube.com",
    ]
    return any(p in text.lower() for p in yt_patterns) or text.startswith(("http://", "https://"))

def _extract_available_formats(info: dict) -> list:
    """
    Build a format menu from yt-dlp's info dict.
    Always includes Best + any detected heights + three MP3 bitrates.
    """
    formats  = info.get("formats") or []
    heights  = sorted(set(
        f.get("height") for f in formats
        if f.get("height") and f.get("vcodec") not in (None, "none", "")
    ), reverse=True)
    label_map = {
        2160: "4K", 1440: "1440p", 1080: "1080p", 720: "720p",
        480:  "480p", 360:  "360p",  240:  "240p", 144: "144p",
    }
    result = [{"label": "Best", "fmt_value": "bestvideo+bestaudio/best",
               "fmt_type": "video"}]
    for h in heights:
        if h in label_map:
            result.append({
                "label":     label_map[h],
                "fmt_value": (f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]"
                              f"/bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"),
                "fmt_type":  "video",
            })
    for bps in ["320", "192", "128"]:
        result.append({"label": f"MP3 {bps}k",
                       "fmt_value": "bestaudio/best",
                       "fmt_type": f"audio-{bps}"})
    return result


# ── Workers ───────────────────────────────────────────────────────────────────

class FormatFetchWorker(QThread):
    sig_result = pyqtSignal(dict)
    sig_error  = pyqtSignal(str)

    def __init__(self, url: str):
        super().__init__()
        self.url   = url.strip()
        self._stop = False

    def cancel(self): self._stop = True

    def run(self):
        flat_opts = {"quiet": True, "no_warnings": True,
                     "skip_download": True, "extract_flat": "in_playlist"}
        full_opts = {"quiet": True, "no_warnings": True, "skip_download": True}
        if FFMPEG_DIR:
            flat_opts["ffmpeg_location"] = FFMPEG_DIR
            full_opts["ffmpeg_location"] = FFMPEG_DIR

        try:
            with yt_dlp.YoutubeDL(flat_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
        except Exception as e:
            m = str(e)
            if "ERROR:" in m:
                m = m.split("ERROR:")[-1].strip()
            self.sig_error.emit(m[:120])
            return

        if self._stop or not info:
            return

        is_playlist = info.get("_type") == "playlist"

        if is_playlist:
            raw_entries = info.get("entries") or []
            entries = []
            for e in raw_entries:
                if not e:
                    continue
                u = e.get("url") or ""
                vid_id = e.get("id") or ""
                if not u.startswith("http") and vid_id:
                    u = f"https://www.youtube.com/watch?v={vid_id}"
                if u:
                    thumb = (e.get("thumbnails") or [{}])[-1].get("url", "") or e.get("thumbnail", "")
                    entries.append({
                        "url": u,
                        "title": e.get("title", "Video"),
                        "thumbnail": thumb,
                    })

            sample_url = entries[0]["url"] if entries else self.url
            try:
                with yt_dlp.YoutubeDL(full_opts) as ydl:
                    sample = ydl.extract_info(sample_url, download=False)
                avail = _extract_available_formats(sample)
            except Exception:
                avail = _extract_available_formats({})

            thumb = (info.get("thumbnails") or [{}])[-1].get("url", "") or info.get("thumbnail", "")
            self.sig_result.emit({
                "title":             info.get("title", "Playlist"),
                "duration":          0,
                "thumbnail":         thumb,
                "is_playlist":       True,
                "entries":           entries,
                "available_formats": avail,
            })
        else:
            avail = _extract_available_formats(info)
            thumb = (info.get("thumbnails") or [{}])[-1].get("url", "") or info.get("thumbnail", "")
            self.sig_result.emit({
                "title":             info.get("title", "Unknown"),
                "duration":          info.get("duration", 0),
                "thumbnail":         thumb,
                "is_playlist":       False,
                "entries":           [],
                "available_formats": avail,
            })


class ThumbnailWorker(QThread):
    sig_data = pyqtSignal(bytes)

    def __init__(self, url: str):
        super().__init__()
        self.url = url.strip()

    def run(self):
        if not self.url or not self.url.startswith("http"):
            return
        try:
            req = urllib.request.Request(
                self.url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=8) as r:
                self.sig_data.emit(r.read())
        except Exception:
            pass


class DownloadWorker(QThread):
    sig_progress = pyqtSignal(float, str, str)   # pct, speed, eta
    sig_done     = pyqtSignal(bool, str)          # ok, msg

    def __init__(self, url, fmt_value, fmt_type, out_dir, subtitles=False):
        super().__init__()
        self.url       = url.strip()
        self.fmt_value = fmt_value
        self.fmt_type  = fmt_type
        self.out_dir   = str(out_dir)
        self.subtitles = subtitles
        self._stop     = False

    def cancel(self): self._stop = True

    def run(self):
        is_audio = self.fmt_type.startswith("audio")
        bitrate  = self.fmt_type.split("-")[1] if is_audio else "192"

        os.makedirs(self.out_dir, exist_ok=True)

        if FFMPEG_DIR is None:
            if is_audio:
                self.sig_done.emit(
                    False,
                    "MP3 export requires ffmpeg. Set the path in the footer.")
                return
            fmt = "bestvideo+bestaudio/best"
            self.sig_progress.emit(
                0, "⚠ ffmpeg missing — downloading best available stream", "")
        else:
            fmt = self.fmt_value

        pp = []
        if is_audio:
            pp.append({"key": "FFmpegExtractAudio",
                       "preferredcodec": "mp3", "preferredquality": bitrate})

        def hook(d):
            if self._stop:
                raise Exception("Cancelled")
            s = d.get("status", "")
            if s == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
                done  = d.get("downloaded_bytes", 0)
                pct   = (done / total * 100) if total else 0
                self.sig_progress.emit(pct, _spd(d.get("speed")), _eta(d.get("eta")))
            elif s == "finished":
                self.sig_progress.emit(100.0, "", "")

        opts = {
            "format":              fmt,
            "outtmpl":             os.path.join(self.out_dir, "%(title)s.%(ext)s"),
            "progress_hooks":      [hook],
            "postprocessors":      pp,
            "merge_output_format": "mp4" if (not is_audio and FFMPEG_DIR) else None,
            "windowsfilenames":    True,
            "noplaylist":          True,
            "quiet":               True,
            "no_warnings":         True,
        }
        if FFMPEG_DIR:
            opts["ffmpeg_location"] = FFMPEG_DIR
        if self.subtitles and not is_audio:
            opts["writesubtitles"]     = True
            opts["writeautomaticsub"]  = True
            opts["subtitlesformat"]    = "srt/vtt/best"
            opts["subtitleslangs"]     = ["en", "en-orig", "en-US", "en-GB"]

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([self.url])
            self.sig_done.emit(True, "")
        except Exception as e:
            m = str(e)
            if "Cancelled" in m:
                m = "Cancelled"
            elif "ERROR:" in m:
                m = m.split("ERROR:")[-1].strip()
            self.sig_done.emit(False, m[:120])


# ── Download Manager ──────────────────────────────────────────────────────────

class DownloadManager(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._limit   = 2
        self._active  = 0
        self._pending: list[tuple] = []

    @property
    def limit(self): return self._limit

    @limit.setter
    def limit(self, v: int):
        self._limit = max(1, min(4, v))
        self._flush()

    def submit(self, row, worker: DownloadWorker, on_done_cb):
        def _finished(ok, msg):
            on_done_cb(row, ok, msg)
            self._active -= 1
            self._flush()
        worker.sig_done.connect(_finished)

        if self._active < self._limit:
            self._active += 1
            row.set_status("downloading")
            worker.start()
        else:
            pos = len(self._pending) + 1
            row.set_status("waiting", f"#{pos} in queue")
            self._pending.append((row, worker, on_done_cb))

    def remove(self, row):
        """Safely remove a row from pending queue if it's waiting."""
        self._pending = [item for item in self._pending if item[0] is not row]
        for i, (pending_row, _w, _cb) in enumerate(self._pending):
            pending_row.set_status("waiting", f"#{i + 1} in queue")

    def _flush(self):
        while self._active < self._limit and self._pending:
            row, worker, _ = self._pending.pop(0)
            self._active += 1
            row.set_status("downloading")
            worker.start()
        for i, (pending_row, _w, _cb) in enumerate(self._pending):
            pending_row.set_status("waiting", f"#{i + 1} in queue")

    def cancel_all(self, active_workers: list | None = None):
        for row, worker, _ in self._pending:
            worker.cancel()
            row.set_status("cancelled")
        self._pending.clear()
        if active_workers:
            for w in active_workers:
                if hasattr(w, "cancel"):
                    w.cancel()


# ── SparkLine ─────────────────────────────────────────────────────────────────

class SparkLine(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(72, 18)
        self._data: deque = deque(maxlen=20)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.hide()

    def push(self, speed_bytes: float):
        self._data.append(speed_bytes / 1e6)
        if not self.isVisible(): self.show()
        self.update()

    def clear(self):
        self._data.clear()
        self.hide()

    def paintEvent(self, _):
        if len(self._data) < 2: return
        p    = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        data = list(self._data)
        mx   = max(data) or 1.0
        w, h = self.width(), self.height()
        step = w / (len(data) - 1)
        pts  = [QPointF(i * step, h - (v / mx * (h - 2))) for i, v in enumerate(data)]
        fill = QPainterPath()
        fill.moveTo(pts[0])
        for pt in pts[1:]: fill.lineTo(pt)
        fill.lineTo(pts[-1].x(), h)
        fill.lineTo(pts[0].x(), h)
        fill.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.fillPath(fill, QColor(CYAN + "28"))
        line = QPainterPath()
        line.moveTo(pts[0])
        for pt in pts[1:]: line.lineTo(pt)
        p.setPen(QPen(QColor(CYAN + "bb"), 1.2))
        p.drawPath(line)


# ── Thumbnail ─────────────────────────────────────────────────────────────────

class ThumbnailWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(76, 44)
        self._pm: QPixmap | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def set_bytes(self, data: bytes):
        pm = QPixmap()
        pm.loadFromData(data)
        if not pm.isNull():
            self._pm = pm.scaled(76, 44,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation)
        self.update()

    def paintEvent(self, _):
        p    = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, 76, 44), 5, 5)
        p.setClipPath(clip)
        if self._pm and not self._pm.isNull():
            x = (76 - self._pm.width()) // 2
            y = (44 - self._pm.height()) // 2
            p.drawPixmap(x, y, self._pm)
        else:
            g = QLinearGradient(0, 0, 76, 44)
            g.setColorAt(0, QColor(LINE2))
            g.setColorAt(1, QColor(LINE))
            p.fillPath(clip, QBrush(g))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(0, 0, 76, 44), Qt.AlignmentFlag.AlignCenter, "▶")


# ── Row ───────────────────────────────────────────────────────────────────────

_ROW_NORMAL = 90
_ROW_PICKER = 134   # expanded height when quality picker is visible

_FMT_BTN_SS = f"""
    QPushButton {{
        background: {PANEL}; border: 1px solid {LINE2}; border-radius: 4px;
        color: {TEXT2}; font-size: 10px;
        font-family: 'Cascadia Code','Consolas',monospace;
        padding: 0 9px; min-width: 0;
    }}
    QPushButton:hover {{
        background: {CYAN}14; border-color: {CYAN}99; color: {CYAN};
    }}
    QPushButton:pressed {{ background: {CYAN}22; }}
"""


class Row(QWidget):
    sig_remove          = pyqtSignal(object)
    sig_retry           = pyqtSignal(object)           # Fix #14
    sig_format_selected = pyqtSignal(object, dict)     # new: (self, fmt_dict)

    _STRIPE = {
        "queued":         MUTED,
        "waiting":        WARN,
        "fetching":       WARN,
        "select_quality": CYAN,
        "downloading":    CYAN,
        "done":           SUCCESS,
        "error":          ERROR,
        "cancelled":      MUTED,
    }
    _BADGE = {
        "queued":         (TEXT2,   "QUEUED"),
        "waiting":        (WARN,    "WAITING"),
        "fetching":       (WARN,    "FETCHING"),
        "select_quality": (CYAN,    "SELECT QUALITY"),
        "downloading":    (CYAN,    "DOWNLOADING"),
        "done":           (SUCCESS, "DONE"),
        "error":          (ERROR,   "ERROR"),
        "cancelled":      (MUTED,   "CANCELLED"),
    }

    def __init__(self, url: str, out_dir: str, idx: int,
                 subtitles: bool = False,
                 known_fmt: dict | None = None):
        super().__init__()
        # Fix #3 — stable unique key; never use id(self)
        self.url       = url
        self.out_dir   = out_dir
        self.idx       = idx
        self.subtitles = subtitles        # Fix #8 — persisted properly
        self.fmt_label = known_fmt["label"]     if known_fmt else ""
        self.fmt_value = known_fmt["fmt_value"] if known_fmt else ""
        self.fmt_type  = known_fmt["fmt_type"]  if known_fmt else ""
        self.status    = "queued"
        self.setFixedHeight(_ROW_NORMAL)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._hovered  = False
        self._build()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build(self):
        rl = QHBoxLayout(self)
        rl.setContentsMargins(0, 0, 14, 0)
        rl.setSpacing(0)

        # Left stripe
        self._stripe = QFrame()
        self._stripe.setFixedWidth(2)
        self._stripe.setStyleSheet(f"background: {MUTED}; border-radius: 1px;")
        rl.addWidget(self._stripe)
        rl.addSpacing(14)

        # Thumbnail
        self._thumb = ThumbnailWidget()
        rl.addWidget(self._thumb, alignment=Qt.AlignmentFlag.AlignVCenter)
        rl.addSpacing(14)

        # Content column
        col = QVBoxLayout()
        col.setSpacing(4)
        col.setContentsMargins(0, 12, 0, 12)

        # R1: title + badge
        r1 = QHBoxLayout(); r1.setSpacing(10)
        self._lbl_title = QLabel("Fetching…")
        self._lbl_title.setStyleSheet(
            f"color: {TEXT}; font-size: 13px; font-weight: 600;")
        self._lbl_badge = QLabel("QUEUED")
        self._lbl_badge.setStyleSheet(
            f"color: {TEXT2}; font-size: 9px; font-weight: 700; letter-spacing: 1.2px;")
        r1.addWidget(self._lbl_title, 1)
        r1.addWidget(self._lbl_badge)
        col.addLayout(r1)

        # R2: meta + sparkline + speed/eta + open-folder
        r2 = QHBoxLayout(); r2.setSpacing(8)
        self._lbl_meta = QLabel(_shorten_url(self.url))
        self._lbl_meta.setStyleSheet(
            f"color: {MUTED}; font-size: 10px;"
            f"font-family: 'Cascadia Code','Consolas',monospace;")
        r2.addWidget(self._lbl_meta, 1)

        self._spark = SparkLine()
        r2.addWidget(self._spark)

        self._lbl_speed = QLabel("")
        self._lbl_speed.setStyleSheet(
            f"color: {TEXT2}; font-size: 10px;"
            f"font-family: 'Cascadia Code','Consolas',monospace;")
        r2.addWidget(self._lbl_speed)

        self._btn_folder = QPushButton("↗ Open Folder")
        self._btn_folder.setFixedHeight(22)
        self._btn_folder.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: 1px solid {LINE2};
                border-radius: 4px; color: {TEXT2};
                font-size: 10px; padding: 0 8px;
            }}
            QPushButton:hover {{ border-color: {SUCCESS}; color: {SUCCESS}; }}
        """)
        self._btn_folder.clicked.connect(lambda: _open_path(self.out_dir))
        self._btn_folder.hide()
        r2.addWidget(self._btn_folder)
        col.addLayout(r2)

        # R3: Quality picker panel (hidden until formats arrive) — NEW
        self._fmt_panel = QWidget()
        self._fmt_panel.setVisible(False)
        self._fmt_layout = QHBoxLayout(self._fmt_panel)
        self._fmt_layout.setContentsMargins(0, 2, 0, 0)
        self._fmt_layout.setSpacing(5)
        col.addWidget(self._fmt_panel)

        # R4: progress bar
        self._pbar = QProgressBar()
        self._pbar.setRange(0, 100)
        self._pbar.setValue(0)
        self._pbar.setFixedHeight(2)
        self._pbar.setTextVisible(False)
        col.addWidget(self._pbar)

        rl.addLayout(col, 1)

        # Right buttons: retry (fix #14) + remove, stacked vertically
        btn_col = QVBoxLayout()
        btn_col.setSpacing(4)
        btn_col.setContentsMargins(8, 0, 0, 0)
        btn_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self._btn_retry = QPushButton("↺")
        self._btn_retry.setFixedSize(22, 22)
        self._btn_retry.setToolTip("Retry")
        self._btn_retry.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none;
                color: {MUTED}; font-size: 14px; border-radius: 4px;
            }}
            QPushButton:hover {{ background: {CYAN}18; color: {CYAN}; }}
        """)
        self._btn_retry.clicked.connect(lambda: self.sig_retry.emit(self))
        self._btn_retry.hide()

        self._btn_rm = QPushButton("✕")
        self._btn_rm.setFixedSize(22, 22)
        self._btn_rm.setToolTip("Remove")
        self._btn_rm.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none;
                color: {MUTED}; font-size: 11px; border-radius: 4px;
            }}
            QPushButton:hover {{ background: {ERROR}18; color: {ERROR}; }}
        """)
        self._btn_rm.clicked.connect(lambda: self.sig_remove.emit(self))

        btn_col.addWidget(self._btn_retry)
        btn_col.addWidget(self._btn_rm)
        rl.addLayout(btn_col)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(ROW_H if self._hovered else ROW))

    def enterEvent(self, e): self._hovered = True;  self.update()
    def leaveEvent(self, e): self._hovered = False; self.update()

    # ── Quality picker ────────────────────────────────────────────────────────

    def show_format_picker(self, formats: list):
        """Populate and reveal the inline quality button row."""
        # Clear old buttons
        while self._fmt_layout.count():
            item = self._fmt_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        lbl = QLabel("Quality:")
        lbl.setStyleSheet(f"color: {TEXT2}; font-size: 10px;")
        self._fmt_layout.addWidget(lbl)

        for fmt in formats:
            btn = QPushButton(fmt["label"])
            btn.setFixedHeight(22)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setStyleSheet(_FMT_BTN_SS)
            btn.clicked.connect(
                lambda _checked=False, f=fmt: self.sig_format_selected.emit(self, f))
            self._fmt_layout.addWidget(btn)

        self._fmt_layout.addStretch()
        self._fmt_panel.setVisible(True)
        self.setFixedHeight(_ROW_PICKER)

    def hide_format_picker(self):
        self._fmt_panel.setVisible(False)
        self.setFixedHeight(_ROW_NORMAL)

    def set_format(self, fmt: dict):
        """Record the chosen format and update the meta label."""
        self.fmt_label = fmt["label"]
        self.fmt_value = fmt["fmt_value"]
        self.fmt_type  = fmt["fmt_type"]
        base = _shorten_url(self.url)
        if self.fmt_label:
            self._lbl_meta.setText(f"{base}  ·  {self.fmt_label}")

    # ── Public API ────────────────────────────────────────────────────────────

    def set_title(self, t: str, duration: float = 0):
        fm = QFontMetrics(self._lbl_title.font())
        self._lbl_title.setText(fm.elidedText(t, Qt.TextElideMode.ElideRight, 520))
        self._lbl_title.setToolTip(t)
        if duration:
            base = _shorten_url(self.url)
            parts = [base]
            if self.fmt_label:
                parts.append(self.fmt_label)
            parts.append(_dur(duration))
            self._lbl_meta.setText("  ·  ".join(parts))

    def set_thumbnail(self, data: bytes):
        self._thumb.set_bytes(data)

    def set_status(self, s: str, msg: str = ""):
        self.status = s
        stripe_c           = self._STRIPE.get(s, MUTED)
        badge_c, badge_txt = self._BADGE.get(s, (MUTED, s.upper()))

        self._stripe.setStyleSheet(f"background: {stripe_c}; border-radius: 1px;")
        self._lbl_badge.setText(badge_txt)
        self._lbl_badge.setStyleSheet(
            f"color: {badge_c}; font-size: 9px; font-weight: 700; letter-spacing: 1.2px;")

        if s == "waiting" and msg:
            # Fix #11 — queue position shown in the speed slot
            self._lbl_speed.setText(msg)
            self._lbl_speed.setStyleSheet(
                f"color: {WARN}; font-size: 10px;"
                f"font-family: 'Cascadia Code','Consolas',monospace;")

        elif s == "downloading":
            self._btn_retry.hide()
            self._lbl_speed.setText("")
            self._lbl_speed.setStyleSheet(
                f"color: {TEXT2}; font-size: 10px;"
                f"font-family: 'Cascadia Code','Consolas',monospace;")
            self._pbar.setStyleSheet(
                f"QProgressBar {{ background: {LINE}; border: none; border-radius: 2px; }}"
                f"QProgressBar::chunk {{ background: {CYAN}; border-radius: 2px; }}")

        elif s == "done":
            self._pbar.setValue(100)
            self._pbar.setStyleSheet(
                f"QProgressBar {{ background: {LINE}; border: none; border-radius: 2px; }}"
                f"QProgressBar::chunk {{ background: {SUCCESS}; border-radius: 2px; }}")
            self._spark.clear()
            self._lbl_speed.hide()
            self._btn_folder.show()
            self._btn_retry.hide()

        elif s == "error":
            self._pbar.setStyleSheet(
                f"QProgressBar {{ background: {LINE}; border: none; border-radius: 2px; }}"
                f"QProgressBar::chunk {{ background: {ERROR}; border-radius: 2px; }}")
            if msg:
                self._lbl_speed.setText(msg[:80])
                self._lbl_speed.setStyleSheet(f"color: {ERROR}; font-size: 10px;")
                self._lbl_speed.show()
            self._btn_retry.show()   # Fix #14

    def update_progress(self, pct: float, spd: str, eta: str):
        self._pbar.setValue(int(pct))
        if spd:
            self._lbl_speed.setText(spd + (f"  ·  {eta}" if eta else ""))
            self._lbl_speed.show()
            try:
                mbs  = float(spd.split()[0])
                mult = 1e6 if "MB" in spd else 1e3
                self._spark.push(mbs * mult)
            except Exception:
                pass

    def to_dict(self) -> dict:
        """Fix #8 — subtitles and fmt_label now saved to queue."""
        return {
            "url":       self.url,
            "out_dir":   self.out_dir,
            "subtitles": self.subtitles,
            "fmt_label": self.fmt_label,
            "fmt_value": self.fmt_value,
            "fmt_type":  self.fmt_type,
        }


# ── Simple widgets ────────────────────────────────────────────────────────────

class Divider(QFrame):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(1)
        self.setStyleSheet(f"background: {LINE}; border: none;")


class EmptyState(QWidget):
    def __init__(self):
        super().__init__()
        vl = QVBoxLayout(self)
        vl.setContentsMargins(0, 80, 0, 80)
        vl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        arrow = QLabel("↓")
        arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        arrow.setStyleSheet(f"color: {MUTED}; font-size: 32px; font-weight: 200;")
        h1 = QLabel("No downloads yet")
        h1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h1.setStyleSheet(f"color: {MUTED}; font-size: 13px; font-weight: 500;")
        h2 = QLabel("Paste a URL above, or just copy a YouTube link to auto-fill")
        h2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h2.setStyleSheet(f"color: {MUTED}55; font-size: 11px; margin-top: 4px;")
        vl.addWidget(arrow)
        vl.addSpacing(14)
        vl.addWidget(h1)
        vl.addWidget(h2)


class LogoMark(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(20, 20)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = 10, 10
        p.setPen(QPen(QColor(CYAN + "28"), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(cx - 9, cy - 9, 18, 18)
        p.setPen(QPen(QColor(CYAN + "60"), 1.2))
        p.drawEllipse(cx - 6, cy - 6, 12, 12)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(CYAN))
        p.drawEllipse(cx - 3, cy - 3, 6, 6)


class CyanButton(QPushButton):
    def __init__(self, text):
        super().__init__(text)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setStyleSheet(f"""
            QPushButton {{
                background: {CYAN}; border: none; border-radius: 6px;
                color: #04040a; font-size: 12px; font-weight: 700; letter-spacing: 0.4px;
            }}
            QPushButton:hover {{ background: {WHITE}; color: #04040a; }}
            QPushButton:pressed {{ background: {CYAN_D}; color: #04040a; }}
        """)


class VSep(QFrame):
    def __init__(self, h=22):
        super().__init__()
        self.setFixedSize(1, h)
        self.setStyleSheet(f"background: {LINE2}; border: none;")


class Stepper(QWidget):
    valueChanged = pyqtSignal(int)

    def __init__(self, val=2, lo=1, hi=4):
        super().__init__()
        self._val = val; self._lo = lo; self._hi = hi
        self.setFixedHeight(36)
        hl = QHBoxLayout(self); hl.setContentsMargins(0, 0, 0, 0); hl.setSpacing(0)
        self._btn_m = self._mk_btn("−")
        self._lbl   = QLabel(str(val))
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl.setFixedWidth(28)
        self._lbl.setStyleSheet(f"color: {TEXT}; font-size: 12px; font-weight: 600;")
        self._btn_p = self._mk_btn("+")
        self._btn_m.clicked.connect(lambda: self._change(-1))
        self._btn_p.clicked.connect(lambda: self._change(+1))
        wrap = QFrame()
        wrap.setStyleSheet(
            f"QFrame {{ background: {PANEL}; border: 1px solid {LINE2}; border-radius: 6px; }}")
        wl = QHBoxLayout(wrap); wl.setContentsMargins(0, 0, 0, 0); wl.setSpacing(0)
        wl.addWidget(self._btn_m); wl.addWidget(self._lbl); wl.addWidget(self._btn_p)
        hl.addWidget(wrap)

    def _mk_btn(self, txt):
        b = QPushButton(txt)
        b.setFixedSize(28, 34)
        b.setStyleSheet(f"""
            QPushButton {{ background: transparent; border: none; color: {TEXT2};
                          font-size: 14px; border-radius: 5px; }}
            QPushButton:hover {{ color: {TEXT}; background: {LINE2}; }}
        """)
        return b

    def _change(self, d):
        nv = max(self._lo, min(self._hi, self._val + d))
        if nv != self._val:
            self._val = nv
            self._lbl.setText(str(nv))
            self.valueChanged.emit(nv)

    @property
    def value(self): return self._val


# ── Clipboard Watcher ─────────────────────────────────────────────────────────

class ClipboardWatcher(QObject):
    sig_url = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last = ""
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(600)

    def _poll(self):
        txt = QApplication.clipboard().text().strip()
        if txt != self._last and _is_yt_url(txt):
            self._last = txt
            self.sig_url.emit(txt)

    def reset(self): self._last = ""


# ── Main Window ───────────────────────────────────────────────────────────────

class Studio(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pulsar")
        self.setMinimumSize(860, 580)
        self.resize(1020, 700)

        self._out_dir      = str(Path.home() / "Downloads")
        self._items:       list[Row]                  = []
        self._fmt_wk:      dict[int, FormatFetchWorker] = {}  # row.idx → worker
        self._thumb_wk:    dict[int, ThumbnailWorker]   = {}  # row.idx → worker
        self._dl_wk:       dict[int, DownloadWorker]    = {}  # row.idx → worker
        self._playlist_data: dict[int, list[dict]]      = {}  # row.idx → entries
        self._counter      = 0
        self._anims: list  = []   # Fix #15 — keep hard refs to running animations
        self._manager      = DownloadManager(self)

        self._build()
        self._mk_tray()
        self._clipboard = ClipboardWatcher(self)
        self._clipboard.sig_url.connect(self._on_clipboard_url)
        self._load_queue()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build(self):
        root = QWidget()
        self.setCentralWidget(root)
        vl = QVBoxLayout(root)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)
        vl.addWidget(self._mk_header())
        vl.addWidget(self._mk_input_zone())
        vl.addWidget(self._mk_queue_zone(), 1)
        vl.addWidget(self._mk_footer())

    # ── Header ────────────────────────────────────────────────────────────────

    def _mk_header(self) -> QWidget:
        w = QWidget()
        w.setFixedHeight(48)
        w.setStyleSheet(f"background: {PANEL}; border-bottom: 1px solid {LINE};")
        hl = QHBoxLayout(w); hl.setContentsMargins(22, 0, 22, 0); hl.setSpacing(0)
        hl.addWidget(LogoMark())
        hl.addSpacing(11)
        name = QLabel("PULSAR")
        name.setStyleSheet(
            f"color: {TEXT}; font-size: 11px; font-weight: 700; letter-spacing: 5px;")
        tag = QLabel("capture the signal")
        tag.setStyleSheet(
            f"color: {MUTED}; font-size: 10px; letter-spacing: 0.5px; margin-left: 10px;")
        hl.addWidget(name)
        hl.addWidget(tag)
        hl.addStretch()
        self._hdr_right = QLabel("")
        self._hdr_right.setStyleSheet(f"color: {MUTED}; font-size: 10px;")
        hl.addWidget(self._hdr_right)
        return w

    # ── Input Zone ────────────────────────────────────────────────────────────

    def _mk_input_zone(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet(f"background: {BG};")
        vl = QVBoxLayout(w); vl.setContentsMargins(22, 18, 22, 16); vl.setSpacing(10)

        sec = QLabel("DOWNLOAD")
        sec.setStyleSheet(
            f"color: {MUTED}; font-size: 9px; font-weight: 700; letter-spacing: 2px;")
        vl.addWidget(sec); vl.addSpacing(2)

        # URL row
        ur = QHBoxLayout(); ur.setSpacing(8)
        self._clipboard_dot = QLabel("●")
        self._clipboard_dot.setFixedWidth(14)
        self._clipboard_dot.setToolTip("Clipboard watcher active")
        self._clipboard_dot.setStyleSheet(f"color: {SUCCESS}55; font-size: 9px;")
        self.url_input = QLineEdit()
        self.url_input.setFixedHeight(46)
        self.url_input.setPlaceholderText(
            "Paste a YouTube URL, playlist, or Shorts link")
        self.url_input.returnPressed.connect(self._add)
        btn_paste = QPushButton("Paste")
        btn_paste.setFixedSize(68, 46)
        btn_paste.clicked.connect(self._paste)
        # Label reflects new fetch-first flow
        self.btn_dl = CyanButton("↓  Fetch && Queue")
        self.btn_dl.setFixedSize(148, 46)
        self.btn_dl.clicked.connect(self._add)
        ur.addWidget(self._clipboard_dot)
        ur.addWidget(self.url_input, 1)
        ur.addWidget(btn_paste)
        ur.addWidget(self.btn_dl)
        vl.addLayout(ur)

        # Folder row  (format combo removed — quality chosen per-row after fetch)
        fr = QHBoxLayout(); fr.setSpacing(8)
        self.folder_edit = QLineEdit(self._out_dir)
        self.folder_edit.setFixedHeight(36)
        self.folder_edit.setReadOnly(True)
        btn_browse = QPushButton("Browse")
        btn_browse.setFixedSize(70, 36)
        btn_browse.clicked.connect(self._browse)
        fr.addWidget(self.folder_edit, 1)
        fr.addWidget(btn_browse)
        vl.addLayout(fr)

        # Settings row
        sr = QHBoxLayout(); sr.setSpacing(14)
        lbl_c = QLabel("Concurrent:")
        lbl_c.setStyleSheet(f"color: {TEXT2}; font-size: 11px;")
        self._stepper = Stepper(2, 1, 4)
        self._stepper.valueChanged.connect(lambda v: setattr(self._manager, "limit", v))
        self._chk_subs = QCheckBox("Download subtitles (EN)")
        sr.addWidget(lbl_c)
        sr.addWidget(self._stepper)
        sr.addSpacing(8)
        sr.addWidget(VSep())
        sr.addSpacing(8)
        sr.addWidget(self._chk_subs)
        sr.addStretch()
        vl.addLayout(sr)

        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {LINE}; border: none;")
        vl.addSpacing(2)
        vl.addWidget(div)
        return w

    # ── Queue Zone ────────────────────────────────────────────────────────────

    def _mk_queue_zone(self) -> QWidget:
        outer = QWidget()
        outer.setStyleSheet(f"background: {BG};")
        vl = QVBoxLayout(outer); vl.setContentsMargins(0, 0, 0, 0); vl.setSpacing(0)

        tb = QWidget(); tb.setFixedHeight(38)
        tb.setStyleSheet(f"background: {BG};")
        hl = QHBoxLayout(tb); hl.setContentsMargins(22, 0, 16, 0)
        ql = QLabel("QUEUE")
        ql.setStyleSheet(
            f"color: {MUTED}; font-size: 9px; font-weight: 700; letter-spacing: 2px;")
        self._lbl_count = QLabel("")
        self._lbl_count.setStyleSheet(f"color: {MUTED}; font-size: 10px;")
        self._btn_clear = QPushButton("Clear finished")
        self._btn_clear.setFixedHeight(26)
        self._btn_clear.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: 1px solid {LINE2};
                border-radius: 5px; color: {MUTED}; font-size: 10px; padding: 0 10px;
            }}
            QPushButton:hover {{ border-color: {MUTED}; color: {TEXT2}; }}
        """)
        self._btn_clear.clicked.connect(self._clear_done)
        hl.addWidget(ql); hl.addSpacing(10); hl.addWidget(self._lbl_count)
        hl.addStretch(); hl.addWidget(self._btn_clear)
        vl.addWidget(tb)

        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {LINE}; border: none;")
        vl.addWidget(div)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("border: none; background: transparent;")
        self._q_container = QWidget()
        self._q_container.setStyleSheet(f"background: {BG};")
        self._q_vl = QVBoxLayout(self._q_container)
        self._q_vl.setContentsMargins(0, 0, 0, 0)
        self._q_vl.setSpacing(0)
        self._empty = EmptyState()
        self._q_vl.addWidget(self._empty)
        self._q_vl.addStretch()
        scroll.setWidget(self._q_container)
        self._scroll = scroll
        vl.addWidget(scroll, 1)
        return outer

    # ── Footer ────────────────────────────────────────────────────────────────

    def _mk_footer(self) -> QWidget:
        outer = QWidget()
        outer.setStyleSheet(f"background: {PANEL}; border-top: 1px solid {LINE};")
        vl = QVBoxLayout(outer); vl.setContentsMargins(0, 0, 0, 0); vl.setSpacing(0)

        bar = QWidget(); bar.setFixedHeight(30)
        bar.setStyleSheet("background: transparent;")
        hl = QHBoxLayout(bar); hl.setContentsMargins(22, 0, 22, 0); hl.setSpacing(7)

        if FFMPEG_DIR is not None:
            disp_path = Path(FFMPEG_DIR).name if os.path.isfile(FFMPEG_DIR) else FFMPEG_DIR
            dc, msg = SUCCESS, f"ffmpeg via {FFMPEG_SRC}  ·  {disp_path}"
        else:
            dc, msg = WARN, "ffmpeg not found. Set path below or add to PATH."

        self._dot = QLabel("●")
        self._dot.setStyleSheet(f"color: {dc}; font-size: 9px;")
        self._lbl_ff = QLabel(msg)
        self._lbl_ff.setStyleSheet(
            f"color: {MUTED}; font-size: 10px;"
            f"font-family: 'Cascadia Code','Consolas',monospace;")
        hl.addWidget(self._dot); hl.addWidget(self._lbl_ff); hl.addStretch()
        self._footer_stats = QLabel("")
        self._footer_stats.setStyleSheet(f"color: {MUTED}; font-size: 10px;")
        hl.addWidget(self._footer_stats)
        vl.addWidget(bar)

        if FFMPEG_DIR is None:
            ob = QWidget(); ob.setFixedHeight(34)
            ob.setStyleSheet(
                f"background: transparent; border-top: 1px solid {LINE};")
            ol = QHBoxLayout(ob); ol.setContentsMargins(22, 0, 22, 0); ol.setSpacing(8)
            hint = QLabel("ffmpeg path:")
            hint.setStyleSheet(f"color: {MUTED}; font-size: 10px;")
            self._ff_path = QLineEdit()
            self._ff_path.setFixedHeight(24)
            self._ff_path.setPlaceholderText(
                r"e.g.  C:\ffmpeg\bin  (contains ffmpeg.exe + ffprobe.exe)")
            self._ff_path.setStyleSheet(f"""
                QLineEdit {{
                    background: {ROW}; border: 1px solid {LINE2}; border-radius: 4px;
                    padding: 0 10px; color: {TEXT}; font-size: 10px;
                    font-family: 'Cascadia Code','Consolas',monospace;
                }}
                QLineEdit:focus {{ border-color: {CYAN}; }}
            """)
            self._ff_path.returnPressed.connect(self._apply_ff_override)
            btn_ap = QPushButton("Apply")
            btn_ap.setFixedSize(52, 24)
            btn_ap.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; border: 1px solid {LINE2};
                    border-radius: 4px; color: {TEXT2}; font-size: 10px; padding: 0 8px;
                }}
                QPushButton:hover {{ border-color: {CYAN}; color: {CYAN}; }}
            """)
            btn_ap.clicked.connect(self._apply_ff_override)
            ol.addWidget(hint); ol.addWidget(self._ff_path, 1); ol.addWidget(btn_ap)
            vl.addWidget(ob)
            outer.setFixedHeight(64)
        else:
            outer.setFixedHeight(30)
        return outer

    # ── Tray ──────────────────────────────────────────────────────────────────

    def _mk_tray(self):
        base = Path(getattr(sys, "_MEIPASS", "")) or Path(__file__).parent
        ico_path = base / "icon.ico"
        if not ico_path.exists():
            ico_path = Path(__file__).parent / "icon.ico"

        if ico_path.exists():
            icon = QIcon(str(ico_path))
        else:
            pm = QPixmap(32, 32)
            pm.fill(Qt.GlobalColor.transparent)
            p  = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            cx, cy = 16, 16
            p.setPen(QPen(QColor(CYAN + "30"), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(cx - 14, cy - 14, 28, 28)
            p.setPen(QPen(QColor(CYAN + "70"), 1.8))
            p.drawEllipse(cx - 9, cy - 9, 18, 18)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(CYAN))
            p.drawEllipse(cx - 4, cy - 4, 8, 8)
            p.end()
            icon = QIcon(pm)

        self.setWindowIcon(icon)

        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray = None; return

        self._tray = QSystemTrayIcon(icon, self)
        menu = QMenu()
        act_show = QAction("Open Pulsar", self)
        act_show.triggered.connect(self._show_window)
        act_quit = QAction("Quit", self)
        act_quit.triggered.connect(QApplication.instance().quit)
        menu.addAction(act_show); menu.addSeparator(); menu.addAction(act_quit)
        self._tray.setContextMenu(menu)
        self._tray.setToolTip("Pulsar")
        self._tray.activated.connect(self._tray_activated)
        self._tray.show()

    def _show_window(self):
        self.show(); self.raise_(); self.activateWindow(); self.showNormal()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_window()

    def changeEvent(self, e):
        from PyQt6.QtCore import QEvent
        if (e.type() == QEvent.Type.WindowStateChange
                and self.isMinimized()
                and self._tray is not None):
            QTimer.singleShot(0, self.hide)
        super().changeEvent(e)

    # ── Actions ───────────────────────────────────────────────────────────────

    def _paste(self):
        self.url_input.setText(QApplication.clipboard().text().strip())
        self.url_input.setFocus()
        self._clipboard.reset()

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Output folder", self._out_dir)
        if d:
            self._out_dir = d
            self.folder_edit.setText(d)

    def _on_clipboard_url(self, url: str):
        if not self.url_input.text().strip():
            self.url_input.setText(url)
            self._clipboard_dot.setStyleSheet(f"color: {CYAN}; font-size: 9px;")
            QTimer.singleShot(1500, lambda: self._clipboard_dot.setStyleSheet(
                f"color: {SUCCESS}55; font-size: 9px;"))

    def _add(self):
        url = self.url_input.text().strip()
        # Fix #5 — use _is_yt_url instead of the weak startswith("http") check
        if not url or not _is_yt_url(url):
            self._shake(self.url_input)
            return

        self.url_input.clear()
        self._clipboard.reset()

        self._counter += 1
        row = Row(url, self._out_dir, self._counter,
                  subtitles=self._chk_subs.isChecked())
        row.sig_remove.connect(self._remove)
        row.sig_retry.connect(self._on_retry)
        row.sig_format_selected.connect(self._on_format_selected)

        self._insert_row(row)
        row.set_status("fetching")

        # Fix #10 — FormatFetchWorker stored immediately so it can't be GC'd
        fw = FormatFetchWorker(url)
        fw.sig_result.connect(lambda result, r=row: self._on_fmt_result(r, result))
        fw.sig_error.connect(lambda err, r=row: (
            r in self._items and r.set_status("error", err)))
        # Fix #4 — clean up worker dict when thread finishes
        fw.finished.connect(lambda r=row: self._fmt_wk.pop(r.idx, None))
        fw.start()
        self._fmt_wk[row.idx] = fw   # Fix #3 — keyed by row.idx, not id(row)

    # ── Format fetch result ───────────────────────────────────────────────────

    def _on_fmt_result(self, row: Row, result: dict):
        # Guard: row may have been removed while fetching
        if row not in self._items:
            return

        title     = result.get("title", "")
        thumb_url = result.get("thumbnail", "")
        is_pl     = result.get("is_playlist", False)
        entries   = result.get("entries", [])
        avail     = result.get("available_formats", [])

        # Apply title
        if is_pl:
            n = len(entries)
            display = f"{title}  —  {n} video{'s' if n != 1 else ''}"
            row.set_title(display)
            self._playlist_data[row.idx] = entries
        else:
            row.set_title(title, result.get("duration", 0))

        # Kick off thumbnail fetch
        if thumb_url:
            tw = ThumbnailWorker(thumb_url)
            def _thumb_done(data, r=row):
                # Fix #4 — remove from dict on completion
                self._thumb_wk.pop(r.idx, None)
                if r in self._items:
                    r.set_thumbnail(data)
            tw.sig_data.connect(_thumb_done)
            tw.finished.connect(lambda r=row: self._thumb_wk.pop(r.idx, None))
            tw.start()
            self._thumb_wk[row.idx] = tw   # Fix #3

        # Show the quality picker
        if avail:
            row.show_format_picker(avail)
            row.set_status("select_quality")
        else:
            row.set_status("error", "Could not enumerate formats")

    # ── Format selected ───────────────────────────────────────────────────────

    def _on_format_selected(self, row: Row, fmt: dict):
        if row not in self._items:
            return
        row.set_format(fmt)
        row.hide_format_picker()

        entries = self._playlist_data.pop(row.idx, None)

        if entries:
            # Playlist: replace preview row with individual download rows
            self._remove(row)
            for entry in entries:
                self._add_download_row(
                    url=entry["url"],
                    out_dir=row.out_dir,
                    subtitles=row.subtitles,
                    fmt=fmt,
                    prefetched_title=entry.get("title", ""),
                    prefetched_thumb=entry.get("thumbnail", ""),
                )
        else:
            # Single video: start download immediately
            self._start_download(row, fmt)

    # ── Retry ─────────────────────────────────────────────────────────────────

    def _on_retry(self, row: Row):
        """Fix #14 — retry handler for error rows."""
        if row not in self._items:
            return
        row._btn_retry.hide()
        row._lbl_speed.setText("")
        row._pbar.setValue(0)

        if not row.fmt_value:
            # Format was never selected (fetch itself failed) — re-fetch
            row.set_status("fetching")
            fw = FormatFetchWorker(row.url)
            fw.sig_result.connect(lambda result, r=row: self._on_fmt_result(r, result))
            fw.sig_error.connect(lambda err, r=row: (
                r in self._items and r.set_status("error", err)))
            fw.finished.connect(lambda r=row: self._fmt_wk.pop(r.idx, None))
            fw.start()
            self._fmt_wk[row.idx] = fw
        else:
            # Format known — retry the download directly
            self._start_download(row, {
                "label":     row.fmt_label,
                "fmt_value": row.fmt_value,
                "fmt_type":  row.fmt_type,
            })

    # ── Row helpers ───────────────────────────────────────────────────────────

    def _insert_row(self, row: Row):
        """Attach a row to the queue UI."""
        if self._empty.isVisible():
            self._empty.hide()
        pos = self._q_vl.count() - 1   # before the trailing stretch
        if self._items:
            self._q_vl.insertWidget(pos, Divider())
            pos += 1
        self._q_vl.insertWidget(pos, row)
        self._items.append(row)
        self._refresh()
        QTimer.singleShot(60, lambda: self._scroll.verticalScrollBar().setValue(
            self._scroll.verticalScrollBar().maximum()))

    def _add_download_row(self, url: str, out_dir: str, subtitles: bool,
                          fmt: dict, prefetched_title: str = "",
                          prefetched_thumb: str = ""):
        """
        Create a row that already knows its format and begins downloading.
        Used for: playlist expansion and queue restore.
        Fix #12 — playlist entry thumbnails now fetched here.
        """
        self._counter += 1
        row = Row(url, out_dir, self._counter, subtitles, known_fmt=fmt)
        row.sig_remove.connect(self._remove)
        row.sig_retry.connect(self._on_retry)
        row.sig_format_selected.connect(self._on_format_selected)
        self._insert_row(row)

        if prefetched_title:
            row.set_title(prefetched_title)

        if prefetched_thumb:
            tw = ThumbnailWorker(prefetched_thumb)
            def _done(data, r=row):
                self._thumb_wk.pop(r.idx, None)
                if r in self._items:
                    r.set_thumbnail(data)
            tw.sig_data.connect(_done)
            tw.finished.connect(lambda r=row: self._thumb_wk.pop(r.idx, None))
            tw.start()
            self._thumb_wk[row.idx] = tw   # Fix #3, #4

        self._start_download(row, fmt)

    def _start_download(self, row: Row, fmt: dict):
        """Submit a download to the manager. Manager drives status transitions."""
        row.set_status("queued")   # Fix #7 — manager will flip to waiting/downloading
        dl = DownloadWorker(row.url, fmt["fmt_value"], fmt["fmt_type"],
                            row.out_dir, row.subtitles)
        dl.sig_progress.connect(row.update_progress)
        self._dl_wk[row.idx] = dl   # Fix #3
        self._manager.submit(row, dl, self._on_done)

    def _on_done(self, row: Row, ok: bool, msg: str):
        if row not in self._items:
            return
        row.set_status("done" if ok else "error", msg)
        self._dl_wk.pop(row.idx, None)   # Fix #3, #4
        self._refresh()
        if ok and self._tray:
            self._tray.showMessage(
                "Download complete", row._lbl_title.text(),
                QSystemTrayIcon.MessageIcon.NoIcon, 3000)

    def _remove(self, row: Row):
        # Remove from pending queue in manager if present
        self._manager.remove(row)

        # Cancel any in-flight workers for this row
        for store in (self._dl_wk, self._fmt_wk, self._thumb_wk):
            w = store.pop(row.idx, None)   # Fix #3
            if w and hasattr(w, "cancel"):
                w.cancel()
        self._playlist_data.pop(row.idx, None)

        # Remove preceding divider if present
        idx = self._q_vl.indexOf(row)
        if idx > 0:
            prev = self._q_vl.itemAt(idx - 1)
            if prev and isinstance(prev.widget(), Divider):
                prev.widget().deleteLater()
                self._q_vl.removeItem(prev)
        self._q_vl.removeWidget(row)
        row.deleteLater()
        if row in self._items:
            self._items.remove(row)
        if not self._items:
            self._empty.show()
        self._refresh()

    def _clear_done(self):
        for r in [r for r in self._items
                  if r.status in ("done", "error", "cancelled")]:
            self._remove(r)

    def _refresh(self):
        n   = len(self._items)
        act = sum(1 for r in self._items
                  if r.status in ("fetching", "select_quality",
                                  "downloading", "waiting"))
        dn  = sum(1 for r in self._items if r.status == "done")
        err = sum(1 for r in self._items if r.status == "error")
        self._lbl_count.setText(f"{n} item{'s' if n != 1 else ''}" if n else "")
        self._hdr_right.setText(f"{act} active  ·  {dn} done" if n else "")
        parts = []
        if act: parts.append(f"{act} active")
        if dn:  parts.append(f"{dn} done")
        if err: parts.append(f"{err} failed")
        self._footer_stats.setText("  ·  ".join(parts))

    # ── Queue persistence ─────────────────────────────────────────────────────

    def _save_queue(self):
        # Only save rows that have a format and are still in-progress
        pending = [
            r.to_dict() for r in self._items
            if r.status in ("queued", "waiting", "downloading") and r.fmt_value
        ]
        try:
            QUEUE_FILE.write_text(json.dumps(pending, indent=2))
        except Exception:
            pass

    def _load_queue(self):
        if not QUEUE_FILE.exists():
            return
        try:
            items = json.loads(QUEUE_FILE.read_text())
            for it in items[:20]:
                fmt = {
                    "label":     it.get("fmt_label", "Best"),
                    "fmt_value": it.get("fmt_value", "bestvideo+bestaudio/best"),
                    "fmt_type":  it.get("fmt_type", "video"),
                }
                self._add_download_row(
                    url=it["url"],
                    out_dir=it.get("out_dir", self._out_dir),
                    subtitles=it.get("subtitles", False),   # Fix #8
                    fmt=fmt,
                )
        except Exception:
            pass

    # ── ffmpeg path override ──────────────────────────────────────────────────

    def _apply_ff_override(self):
        global FFMPEG_DIR, FFMPEG_SRC
        field = getattr(self, "_ff_path", None)
        if not field: return
        folder = field.text().strip().strip('"')
        if not folder: return
        p      = Path(folder)
        has_ff = (p.is_dir() and ((p / "ffmpeg.exe").is_file() or (p / "ffmpeg").is_file())) or (p.is_file() and ("ffmpeg" in p.name.lower()))
        if has_ff:
            FFMPEG_DIR = str(p); FFMPEG_SRC = "manual"
            disp = p.name if p.is_file() else str(p)
            self._dot.setStyleSheet(f"color: {SUCCESS}; font-size: 9px;")
            self._lbl_ff.setText(f"ffmpeg via manual  ·  {disp}")
        else:
            self._dot.setStyleSheet(f"color: {ERROR}; font-size: 9px;")
            self._lbl_ff.setText("Path not found or ffmpeg.exe missing")

    # ── Utils ─────────────────────────────────────────────────────────────────

    def _shake(self, w: QWidget):
        """Fix #15 — keep hard references so animations can't be GC'd mid-flight."""
        pos = w.pos()
        a   = QPropertyAnimation(w, b"pos")
        a.setDuration(260)
        a.setEasingCurve(QEasingCurve.Type.OutElastic)
        for t, dx in [(0,0),(0.1,-8),(0.28,8),(0.46,-5),(0.65,3),(0.84,-2),(1,0)]:
            a.setKeyValueAt(t, QPoint(pos.x() + dx, pos.y()))
        a.finished.connect(lambda: self._anims.remove(a) if a in self._anims else None)
        self._anims.append(a)
        a.start()

    def closeEvent(self, e):
        self._save_queue()
        # Fix #13 — cancel_all now also terminates active download workers
        self._manager.cancel_all(active_workers=list(self._dl_wk.values()))
        for w in list(self._fmt_wk.values()):
            w.cancel()
        e.accept()


# ── Entry ─────────────────────────────────────────────────────────────────────

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Pulsar")
    app.setStyle("Fusion")

    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window,     QColor(BG))
    pal.setColor(QPalette.ColorRole.Base,       QColor(PANEL))
    pal.setColor(QPalette.ColorRole.Text,       QColor(TEXT))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Highlight,  QColor(CYAN + "44"))
    app.setPalette(pal)
    app.setStyleSheet(SS)

    win = Studio()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()