import os, sys, time, json, shutil
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from pathlib import Path

# Import pulsar
import pulsar
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer

print("========================================")
print("  PULSAR COMPONENT TEST SUITE")
print("========================================")

app = QApplication.instance() or QApplication(sys.argv)

# 1. Test FFMPEG Resolution
print("\n[TEST 1] FFMPEG Resolution...")
print(f"  FFMPEG_DIR: {pulsar.FFMPEG_DIR}")
print(f"  FFMPEG_SRC: {pulsar.FFMPEG_SRC}")
assert pulsar.FFMPEG_DIR is not None, "FFMPEG_DIR should not be None"
print("  [PASS] FFMPEG detected successfully")

# 2. Test URL Validation
print("\n[TEST 2] URL Validation (_is_yt_url)...")
test_urls = [
    ("https://www.youtube.com/watch?v=jNQXAC9IVRw", True),
    ("https://youtu.be/jNQXAC9IVRw", True),
    ("https://www.youtube.com/shorts/jNQXAC9IVRw", True),
    ("https://www.youtube.com/playlist?list=PL12345", True),
    ("https://music.youtube.com/watch?v=jNQXAC9IVRw", True),
    ("https://m.youtube.com/watch?v=jNQXAC9IVRw", True),
    ("https://www.youtube.com/@TED", True),
    ("invalid_text", False),
    ("", False)
]
for url, expected in test_urls:
    res = pulsar._is_yt_url(url)
    assert res == expected, f"URL validation failed for '{url}': got {res}, expected {expected}"
print("  [PASS] URL validation works for all formats")

# 3. Test Studio Window Initialization
print("\n[TEST 3] Studio Window Initialization...")
win = pulsar.Studio()
assert win is not None
print("  [PASS] Studio window created successfully")

# 4. Test FormatFetchWorker with YouTube Video
print("\n[TEST 4] FormatFetchWorker (Single Video)...")
fetch_res = {}
def on_fetch_result(res):
    fetch_res["data"] = res
    app.quit()
def on_fetch_error(err):
    fetch_res["error"] = err
    app.quit()

fw = pulsar.FormatFetchWorker("https://www.youtube.com/watch?v=jNQXAC9IVRw")
fw.sig_result.connect(on_fetch_result)
fw.sig_error.connect(on_fetch_error)
fw.start()
app.exec()

assert "data" in fetch_res, f"Fetch failed with error: {fetch_res.get('error')}"
data = fetch_res["data"]
print(f"  Title: {data.get('title')}")
print(f"  Duration: {data.get('duration')}s")
print(f"  Available Formats count: {len(data.get('available_formats', []))}")
assert len(data.get("available_formats", [])) > 0, "Should have available formats"
print("  [PASS] FormatFetchWorker fetched metadata and formats")

# 5. Test DownloadWorker - Video Download & Merge
print("\n[TEST 5] DownloadWorker (Video + Audio Merge to MP4)...")
test_out_dir = os.path.abspath("test_output")
os.makedirs(test_out_dir, exist_ok=True)

dl_res = {}
def on_dl_done(ok, msg):
    dl_res["ok"] = ok
    dl_res["msg"] = msg
    app.quit()

def on_dl_prog(pct, spd, eta):
    dl_res["progress"] = pct

# Select 360p format
fmt_360 = "bestvideo[height<=360]+bestaudio/best[height<=360]/best"
dw_video = pulsar.DownloadWorker("https://www.youtube.com/watch?v=jNQXAC9IVRw", fmt_360, "video", test_out_dir)
dw_video.sig_done.connect(on_dl_done)
dw_video.sig_progress.connect(on_dl_prog)
dw_video.start()
app.exec()

assert dl_res.get("ok") is True, f"Video download failed: {dl_res.get('msg')}"
print("  [PASS] Video download & merge completed successfully")

# 6. Test DownloadWorker - MP3 Audio Extraction
print("\n[TEST 6] DownloadWorker (MP3 Audio Extraction)...")
mp3_res = {}
def on_mp3_done(ok, msg):
    mp3_res["ok"] = ok
    mp3_res["msg"] = msg
    app.quit()

dw_mp3 = pulsar.DownloadWorker("https://www.youtube.com/watch?v=jNQXAC9IVRw", "bestaudio/best", "audio-192", test_out_dir)
dw_mp3.sig_done.connect(on_mp3_done)
dw_mp3.start()
app.exec()

assert mp3_res.get("ok") is True, f"MP3 download failed: {mp3_res.get('msg')}"
print("  [PASS] MP3 audio extraction completed successfully")

# 7. Test DownloadWorker - Subtitles Download
print("\n[TEST 7] DownloadWorker (Subtitles Download)...")
sub_res = {}
def on_sub_done(ok, msg):
    sub_res["ok"] = ok
    sub_res["msg"] = msg
    app.quit()

dw_sub = pulsar.DownloadWorker("https://www.youtube.com/watch?v=jNQXAC9IVRw", fmt_360, "video", test_out_dir, subtitles=True)
dw_sub.sig_done.connect(on_sub_done)
dw_sub.start()
app.exec()

assert sub_res.get("ok") is True, f"Subtitle download failed: {sub_res.get('msg')}"
print("  [PASS] Subtitle download completed successfully")

# 8. Test DownloadManager
print("\n[TEST 8] DownloadManager Concurrency & Queue...")
mgr = pulsar.DownloadManager()
mgr.limit = 2
assert mgr.limit == 2

# Create dummy rows
row1 = pulsar.Row("https://www.youtube.com/watch?v=1", test_out_dir, 1)
row2 = pulsar.Row("https://www.youtube.com/watch?v=2", test_out_dir, 2)
row3 = pulsar.Row("https://www.youtube.com/watch?v=3", test_out_dir, 3)

# Test pending removal
mgr._pending.append((row3, None, None))
assert len(mgr._pending) == 1
mgr.remove(row3)
assert len(mgr._pending) == 0
print("  [PASS] DownloadManager handles queue and removal safely")

# 9. Test Queue Persistence
print("\n[TEST 9] Queue Persistence...")
win._items.append(row1)
row1.status = "downloading"
row1.fmt_value = "best"
row1.fmt_label = "Best"
row1.fmt_type = "video"
win._save_queue()
assert pulsar.QUEUE_FILE.exists()
items = json.loads(pulsar.QUEUE_FILE.read_text())
assert len(items) >= 1
print("  [PASS] Queue persistence saved and verified")

# Clean up test output
try:
    shutil.rmtree(test_out_dir)
except Exception:
    pass

print("\n========================================")
print("  ALL 9 TEST SUITES PASSED PERFECTLY!")
print("========================================")
