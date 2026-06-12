# ─── 04 · Extract Audio ───────────────────────────────────────────────────────
#
# Converts MKV videos from the V: drive into mono 22050Hz WAV files
# ready for ML feature extraction and transcription.
#
# USAGE:
#   Extract all videos:
#     python scripts/04_extract_audio.py
#
#   Extract specific videos by index:
#     python scripts/04_extract_audio.py 1 2 3 10 15
#
#   Already-extracted files are skipped automatically — safe to re-run.
# ─────────────────────────────────────────────────────────────────────────────

from pathlib import Path
import os
import subprocess
import sys

ROOT      = Path(__file__).resolve().parent.parent
VIDEO_DIR = r"V:\fortnite funny moments AI data"
AUDIO_DIR = ROOT / "data" / "raw-audio"

AUDIO_DIR.mkdir(parents=True, exist_ok=True)

videos = sorted([f for f in os.listdir(VIDEO_DIR) if f.endswith(".mkv")])

indices = {int(x) for x in sys.argv[1:]} if len(sys.argv) > 1 else None

for video in videos:
    idx = int(video.split(" - ")[0])
    if indices and idx not in indices:
        continue

    name        = os.path.splitext(video)[0]
    input_path  = os.path.join(VIDEO_DIR, video)
    output_path = AUDIO_DIR / f"{name}.wav"

    if output_path.exists():
        print(f"[skip] {video}")
        continue

    print(f"[{idx:03d}] {video}")
    subprocess.run([
        "ffmpeg", "-i", input_path,
        "-vn", "-ar", "22050", "-ac", "1",
        str(output_path), "-y", "-loglevel", "error"
    ])

print("Done.")
