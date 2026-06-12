# ─── 03 · Process TBA Videos ──────────────────────────────────────────────────
#
# Handles videos that could not be downloaded via the playlist script:
# age-restricted videos stored locally as MP4 in the tba/ subfolder.
#
# Remuxes each MP4 → MKV (stream copy, no re-encode) and renames to match
# the manifest numbering scheme, then moves to the main video folder.
#
# USAGE:
#   Dry run — show what would happen, no changes:
#     python scripts/03_process_tba.py --dry-run
#
#   Process all eligible TBA files:
#     python scripts/03_process_tba.py
#
#   Insert the deleted Part 25 Episode 1 at index 051, shifting all
#   existing 051+ files up by one (also updates the manifest CSV):
#     python scripts/03_process_tba.py --insert-deleted
#     python scripts/03_process_tba.py --insert-deleted --dry-run
# ─────────────────────────────────────────────────────────────────────────────

from pathlib import Path
import os
import re
import csv
import subprocess
import argparse

ROOT       = Path(__file__).resolve().parent.parent
TBA_DIR    = r"V:\fortnite funny moments AI data\tba"
OUTPUT_DIR = r"V:\fortnite funny moments AI data"
MANIFEST   = ROOT / "data" / "manifests" / "fully_sorted_data.csv"

SKIP_FILE        = "Forgniye Part 25 Episode 1 (Deleted from Youtube for Extreme Hate Speech and Racism).mp4"
DELETED_TITLE    = "Forgniye Part 25 Episode 1"
DELETED_VIDEO_ID = "bTzjiaWrX8U"
DELETED_DATE     = "2022-06-08"
DELETED_DURATION = "unknown"
INSERT_AT        = 51

parser = argparse.ArgumentParser()
parser.add_argument("--dry-run",        action="store_true")
parser.add_argument("--insert-deleted", action="store_true",
                    help="Insert deleted Part 25 Ep1 at index 051 and shift everything else up.")
args = parser.parse_args()


# ─── --insert-deleted mode ────────────────────────────────────────────────────

def insert_deleted():
    dry     = args.dry_run
    idx_pat = re.compile(r'^(\d{3}) - ')

    to_shift = []
    for f in os.listdir(OUTPUT_DIR):
        if not (f.endswith(".mkv") or f.endswith(".mp4")):
            continue
        m = idx_pat.match(f)
        if m and int(m.group(1)) >= INSERT_AT:
            to_shift.append((int(m.group(1)), f))

    to_shift.sort(reverse=True)
    print(f"Step 1: Shifting {len(to_shift)} file(s) up by 1...\n")

    for idx, filename in to_shift:
        new_name = f"{idx+1:03d}" + filename[3:]
        src = os.path.join(OUTPUT_DIR, filename)
        dst = os.path.join(OUTPUT_DIR, new_name)
        print(f"  {filename}")
        print(f"  → {new_name}")
        if not dry:
            os.rename(src, dst)

    out_name = f"{INSERT_AT:03d} - {DELETED_TITLE} [{DELETED_VIDEO_ID}].mkv"
    src_path = os.path.join(TBA_DIR, SKIP_FILE)
    dst_path = os.path.join(OUTPUT_DIR, out_name)

    print(f"\nStep 2: Insert deleted video as {out_name}")
    if os.path.exists(dst_path):
        print("  (already exists, skipping remux)")
    elif not os.path.exists(src_path):
        print(f"  WARNING: source not found: {src_path}")
        print("  Skipping remux — add the file to tba/ when ready.")
    else:
        print(f"  [{'dry-run' if dry else 'remux'}] {SKIP_FILE}")
        if not dry:
            result = subprocess.run([
                "ffmpeg", "-i", src_path,
                "-c", "copy",
                dst_path, "-y", "-loglevel", "error"
            ])
            print("  ✓ done" if result.returncode == 0 else f"  ✗ ffmpeg failed (exit {result.returncode})")

    print(f"\nStep 3: Updating manifest CSV...")
    with open(MANIFEST, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    new_row = {
        "video_id":    DELETED_VIDEO_ID,
        "upload_date": DELETED_DATE,
        "duration":    DELETED_DURATION,
        "title":       DELETED_TITLE,
    }
    rows.insert(INSERT_AT - 1, new_row)

    if dry:
        print(f"  [dry-run] Would insert row {INSERT_AT}: {new_row}")
        print(f"  Manifest would grow to {len(rows)} rows.")
    else:
        fieldnames = list(rows[0].keys())
        with open(MANIFEST, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        print(f"  ✓ Manifest updated ({len(rows)} rows total).")

    print("\nDone.")


# ─── Normal mode ──────────────────────────────────────────────────────────────

if args.insert_deleted:
    insert_deleted()
else:
    title_map = {}
    with open(MANIFEST, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f), start=1):
            title_map[row["title"].strip()] = (i, row["video_id"].strip())

    mp4_files = sorted([
        f for f in os.listdir(TBA_DIR)
        if f.endswith(".mp4") and f != SKIP_FILE
    ])

    print(f"Found {len(mp4_files)} MP4 file(s) to process.\n")

    matched, unmatched = 0, []

    for filename in mp4_files:
        title = os.path.splitext(filename)[0]
        if title not in title_map:
            unmatched.append(filename)
            print(f"[NO MATCH] {filename}")
            continue

        idx, video_id = title_map[title]
        out_name  = f"{idx:03d} - {title} [{video_id}].mkv"
        src_path  = os.path.join(TBA_DIR, filename)
        dst_path  = os.path.join(OUTPUT_DIR, out_name)

        if os.path.exists(dst_path):
            print(f"[skip]  {out_name}  (already exists)")
            matched += 1
            continue

        print(f"[{'dry-run' if args.dry_run else 'remux'}]  {filename}")
        print(f"         → {out_name}")

        if not args.dry_run:
            result = subprocess.run([
                "ffmpeg", "-i", src_path,
                "-c", "copy",
                dst_path, "-y", "-loglevel", "error"
            ])
            print("         ✓ done" if result.returncode == 0 else f"         ✗ ffmpeg failed (exit {result.returncode})")
        matched += 1

    print(f"\nSummary: {matched} matched, {len(unmatched)} unmatched.")
    if unmatched:
        print("Unmatched files (manual review needed):")
        for f in unmatched:
            print(f"  - {f}")
