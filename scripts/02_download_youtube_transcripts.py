# ─── 02 · Download YouTube Transcripts ───────────────────────────────────────
#
# Downloads YouTube's auto-generated captions for every video in the manifest
# using yt-dlp, which handles age-restricted videos via youtube_cookies.txt.
#
# Deleted videos will have no captions — those are covered by Whisper (06).
#
# Output: data/transcripts/youtube/{NNN} - {title} [{id}].json
#
# Each JSON file contains a list of caption segments:
#   [{"text": "bro what is that", "start": 4.12, "duration": 2.5}, ...]
#
# USAGE:
#   Download all:
#     python scripts/02_download_youtube_transcripts.py
#
#   Single video by ID (useful for testing age-restricted content):
#     python scripts/02_download_youtube_transcripts.py --video-id Xg7pJrAdT4Q
#
#   Dry run — show which videos would be fetched, no downloads:
#     python scripts/02_download_youtube_transcripts.py --dry-run
# ─────────────────────────────────────────────────────────────────────────────

from pathlib import Path
from yt_dlp import YoutubeDL
import csv
import json
import re
import argparse
import tempfile
import os

ROOT         = Path(__file__).resolve().parent.parent
MANIFEST     = ROOT / "data" / "manifests" / "fully_sorted_data.csv"
COOKIES_FILE = ROOT / "youtube_cookies.txt"
OUT_DIR      = ROOT / "data" / "transcripts" / "youtube"
OUT_DIR.mkdir(parents=True, exist_ok=True)

parser = argparse.ArgumentParser()
parser.add_argument("--dry-run", action="store_true")
parser.add_argument("--video-id", type=str, default=None,
                    help="Fetch a single video by ID instead of the full manifest.")
args = parser.parse_args()

with open(MANIFEST, newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

if args.video_id:
    match = next((r for r in rows if r["video_id"].strip() == args.video_id), None)
    rows  = [match] if match else [{"video_id": args.video_id, "title": args.video_id}]

print(f"{'Single video' if args.video_id else 'Manifest loaded'}: {len(rows)} video(s)\n")


def vtt_time_to_seconds(t):
    """Convert VTT timestamp (HH:MM:SS.mmm) to float seconds."""
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def parse_vtt(vtt_path):
    """Parse a VTT subtitle file into [{text, start, duration}] segments."""
    content = Path(vtt_path).read_text(encoding="utf-8")
    pattern = re.compile(
        r'(\d{2}:\d{2}:\d{2}\.\d{3}) --> (\d{2}:\d{2}:\d{2}\.\d{3})[^\n]*\n((?:(?!\n\n)[^\n]+\n?)+)',
        re.MULTILINE,
    )
    segments = []
    seen = set()
    for m in pattern.finditer(content):
        start    = vtt_time_to_seconds(m.group(1))
        end      = vtt_time_to_seconds(m.group(2))
        text     = re.sub(r"<[^>]+>", "", m.group(3)).strip()  # strip VTT inline tags
        key      = (round(start, 1), text)
        if text and key not in seen:
            seen.add(key)
            segments.append({"text": text, "start": start, "duration": round(end - start, 3)})
    return segments


def fetch_transcript(video_id):
    """Download auto-captions via yt-dlp, return parsed segments or None."""
    with tempfile.TemporaryDirectory() as tmpdir:
        opts = {
            "cookiefile":        str(COOKIES_FILE),
            "skip_download":     True,
            "writeautomaticsub": True,
            "subtitleslangs":    ["en"],
            "subtitlesformat":   "vtt",
            "outtmpl":           os.path.join(tmpdir, "%(id)s.%(ext)s"),
            "quiet":             True,
            "no_warnings":       True,
            "ignoreerrors":      True,
        }
        with YoutubeDL(opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={video_id}"])

        vtt_files = list(Path(tmpdir).glob("*.vtt"))
        if not vtt_files:
            return None
        return parse_vtt(vtt_files[0])


ok, skipped, failed = 0, 0, 0

for i, row in enumerate(rows, start=1):
    video_id = row["video_id"].strip()
    title    = row["title"].strip()
    label    = f"{i:03d} - {title} [{video_id}]"
    out_path = OUT_DIR / f"{label}.json"

    if out_path.exists():
        print(f"[skip]  {label}")
        skipped += 1
        continue

    if args.dry_run:
        print(f"[fetch] {label}")
        ok += 1
        continue

    segments = fetch_transcript(video_id)

    if segments is None:
        print(f"[none]  {label}  — no captions available")
        failed += 1
        continue

    out_path.write_text(json.dumps(segments, indent=2), encoding="utf-8")
    duration_s = sum(s["duration"] for s in segments)
    print(f"[ok]    {label}  ({len(segments)} segments, {duration_s/60:.1f} min)")
    ok += 1

print(f"\nDone. {ok} fetched, {skipped} skipped, {failed} unavailable.")
