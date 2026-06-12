# ─── 01 · Download Playlist ───────────────────────────────────────────────────
#
# Downloads all videos from the Fortnite playlist in chronological order.
# Reads the manifest CSV for video ordering; downloads to V: drive at highest
# available quality (4K where available, 1080p otherwise) as MKV.
#
# USAGE:
#   Dry run — fetch metadata, write manifest, no download:
#     python scripts/01_download_playlist.py --dry-run
#
#   Full download — reads manifest, downloads all videos:
#     python scripts/01_download_playlist.py
#
#   Safe to interrupt and re-run — already-downloaded videos are skipped
#   automatically via the archive file on the V: drive.
# ─────────────────────────────────────────────────────────────────────────────

from pathlib import Path
from yt_dlp import YoutubeDL
import os
import csv
import argparse

ROOT         = Path(__file__).resolve().parent.parent
PLAYLIST_URL = "https://youtube.com/playlist?list=PL0mEpXC3Ia_BxcTNGsTGlMlA660fRCBdS"
OUTPUT_DIR   = r"V:\fortnite funny moments AI data"
ARCHIVE_FILE = r"V:\fortnite funny moments AI data\downloaded.txt"
COOKIES_FILE = str(ROOT / "youtube_cookies.txt")
MANIFEST     = ROOT / "data" / "manifests" / "fully_sorted_data.csv"
MIN_FREE_GB  = 50

BASE_OPTS = {
    "cookiefile": COOKIES_FILE,
    "ignoreerrors": True,
}

DOWNLOAD_OPTS = {
    **BASE_OPTS,
    "format": "bestvideo+bestaudio/best",
    "merge_output_format": "mkv",
    "download_archive": ARCHIVE_FILE,
    "sleep_interval": 3,
    "max_sleep_interval": 8,
    "ratelimit": 2 * 1024 * 1024,
    "retries": 10,
    "retry_sleep_functions": {"http": lambda n: 30},
    "extractor_args": {"youtube": {"js_runtimes": ["nodejs:C:\\Program Files\\nodejs\\node.exe"]}},
    "postprocessors": [
        {"key": "FFmpegMetadata", "add_metadata": True},
        {"key": "EmbedThumbnail"},
    ],
    "writethumbnail": True,
}


def fetch_and_sort():
    print("Fetching playlist metadata...")
    with YoutubeDL({**BASE_OPTS, "extract_flat": "in_playlist", "quiet": True}) as ydl:
        info = ydl.extract_info(PLAYLIST_URL, download=False)

    entries = [e for e in info.get("entries", []) if e and e.get("id")]
    print(f"Found {len(entries)} videos.")

    if not any(e.get("upload_date") for e in entries):
        print("Dates missing — fetching per-video (one-time, may take a few minutes)...")
        enriched = []
        for e in entries:
            try:
                with YoutubeDL({**BASE_OPTS, "quiet": True}) as ydl:
                    full = ydl.extract_info(f"https://www.youtube.com/watch?v={e['id']}", download=False)
                    enriched.append(full if full else e)
            except Exception:
                enriched.append(e)
        entries = enriched

    return sorted(entries, key=lambda e: e.get("upload_date") or "99999999")


def build_manifest(entries):
    rows = []
    for i, e in enumerate(entries, 1):
        video_id     = e.get("id", "")
        title        = e.get("title", video_id)
        date         = e.get("upload_date", "unknown")
        duration     = e.get("duration")
        duration_fmt = f"{int(duration)//3600}h{(int(duration)%3600)//60}m" if duration else "unknown"
        rows.append({
            "video_id":    video_id,
            "upload_date": date,
            "duration":    duration_fmt,
            "title":       title,
        })
    return rows


def write_manifest(rows):
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nManifest written to: {MANIFEST}")
    print(f"{'#':<6} {'DATE':<12} {'DURATION':<10} TITLE")
    print("─" * 70)
    for i, r in enumerate(rows, 1):
        print(f"{i:<6} {r['upload_date']:<12} {r['duration']:<10} {r['title'][:45]}")
    print(f"\n{len(rows)} videos total. Review the manifest then run without --dry-run.")


def load_manifest():
    with open(MANIFEST, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def free_space_gb(path):
    import ctypes
    free_bytes = ctypes.c_ulonglong(0)
    ctypes.windll.kernel32.GetDiskFreeSpaceExW(
        ctypes.c_wchar_p(path), None, None, ctypes.pointer(free_bytes)
    )
    return free_bytes.value / (1024 ** 3)


def download(rows):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    total = len(rows)
    for i, row in enumerate(rows, 1):
        free_gb = free_space_gb(OUTPUT_DIR)
        if free_gb < MIN_FREE_GB:
            print(f"\nSTOPPED — only {free_gb:.1f} GB free (threshold: {MIN_FREE_GB} GB).")
            print(f"Stopped before: [{i:03d}/{total:03d}] {row['title']}")
            break

        print(f"[{i:03d}/{total:03d}] {row['upload_date']} — {row['title']}  |  {free_gb:.1f} GB free")
        opts = {
            **DOWNLOAD_OPTS,
            "outtmpl": os.path.join(OUTPUT_DIR, f"{i:03d} - %(title)s [%(id)s].%(ext)s"),
        }
        with YoutubeDL(opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={row['video_id']}"])
    else:
        print("\nDone. All videos downloaded to:", OUTPUT_DIR)


parser = argparse.ArgumentParser(description="Download Fortnite playlist videos.")
parser.add_argument("--dry-run", action="store_true",
                    help="Fetch metadata, write manifest, do not download.")
args = parser.parse_args()

if args.dry_run:
    entries = fetch_and_sort()
    rows    = build_manifest(entries)
    write_manifest(rows)
else:
    if MANIFEST.exists():
        print(f"Using existing manifest: {MANIFEST}")
        rows = load_manifest()
    else:
        print("No manifest found — fetching metadata first...")
        entries = fetch_and_sort()
        rows    = build_manifest(entries)
        write_manifest(rows)
        print("\nStarting download...\n")
    download(rows)
