# ─── 07 · Combine Whisper + YAMNet → JSON + TXT ──────────────────────────────
#
# Merges the Whisper transcript and YAMNet audio event detections for a video
# into two output files:
#
#   data/transcripts/combined/{stem}.json  — unified timeline (machine-readable)
#   data/transcripts/combined/{stem}.txt   — human-readable timeline with
#                                            timestamps, speech, and flagged
#                                            laughter/energy events
#
# USAGE:
#     python scripts/07_combine.py
# ─────────────────────────────────────────────────────────────────────────────

from pathlib import Path
import json
import sys

ROOT         = Path(__file__).resolve().parent.parent
WHISPER_DIR  = ROOT / "data" / "transcripts" / "whisper"
YAMNET_DIR   = ROOT / "data" / "transcripts" / "yamnet"
COMBINED_DIR = ROOT / "data" / "transcripts" / "combined"
COMBINED_DIR.mkdir(parents=True, exist_ok=True)

LAUGHTER_CLASSES = {"Laughter", "Chuckle, snort", "Baby laughter", "Giggle"}
ENERGY_CLASSES   = {"Crowd", "Cheering", "Screaming", "Shout"}


def ts(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


def combine(stem):
    whisper_path = WHISPER_DIR / f"{stem}.json"
    yamnet_path  = YAMNET_DIR  / f"{stem}.json"

    has_whisper = whisper_path.exists()
    has_yamnet  = yamnet_path.exists()

    if not has_whisper and not has_yamnet:
        print(f"[skip] {stem}  — no outputs found yet")
        return

    # ── Build unified timeline ──────────────────────────────────────────────
    timeline = []

    if has_whisper:
        data = json.loads(whisper_path.read_text(encoding="utf-8"))
        duration = data.get("duration", 0)
        for seg in data["segments"]:
            timeline.append({
                "time": seg["start"],
                "type": "speech",
                "text": seg["text"].strip(),
            })

    if has_yamnet:
        data = json.loads(yamnet_path.read_text(encoding="utf-8"))
        if not has_whisper:
            duration = data.get("duration", 0)
        for e in data["events"]:
            cls = e["class"]
            timeline.append({
                "time":  e["time"],
                "type":  "laughter" if cls in LAUGHTER_CLASSES else "energy",
                "class": cls,
                "score": e["score"],
            })

    timeline.sort(key=lambda e: e["time"])

    laugh_count  = sum(1 for e in timeline if e["type"] == "laughter")
    energy_count = sum(1 for e in timeline if e["type"] == "energy")

    # ── Write combined JSON ─────────────────────────────────────────────────
    json_out = COMBINED_DIR / f"{stem}.json"
    json_out.write_text(json.dumps({
        "source":   stem,
        "duration": round(duration, 2),
        "sources":  {"whisper": has_whisper, "yamnet": has_yamnet},
        "stats":    {"laughter_events": laugh_count, "energy_events": energy_count},
        "timeline": timeline,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    # ── Write readable TXT ──────────────────────────────────────────────────
    lines = []
    lines.append("─" * 72)
    lines.append(f"  {stem}")
    sources = []
    if has_whisper: sources.append("Whisper")
    if has_yamnet:  sources.append("YAMNet")
    lines.append(f"  Sources : {', '.join(sources)}")
    lines.append(f"  Duration: {duration/60:.1f} min")
    lines.append("─" * 72 + "\n")

    for e in timeline:
        if e["type"] == "speech":
            lines.append(f"[{ts(e['time'])}]  {e['text']}")
        elif e["type"] == "laughter":
            lines.append(f"[{ts(e['time'])}]  >>> LAUGHTER ({e['class']}  {e['score']:.2f}) <<<")
        else:
            lines.append(f"[{ts(e['time'])}]  ^^^ {e['class'].upper()}  ({e['score']:.2f}) ^^^")

    lines.append(f"\n{'─' * 72}")
    lines.append(f"  Laughter events : {laugh_count}")
    lines.append(f"  Energy events   : {energy_count}")
    lines.append("─" * 72)

    txt_out = COMBINED_DIR / f"{stem}.txt"
    txt_out.write_text("\n".join(lines), encoding="utf-8")

    print(f"[ok]  {stem}")
    print(f"      {laugh_count} laughter  |  {energy_count} energy")
    print(f"      {json_out.relative_to(ROOT)}")
    print(f"      {txt_out.relative_to(ROOT)}")


# ─── Entry point ──────────────────────────────────────────────────────────────

stems = sorted({p.stem for p in list(WHISPER_DIR.glob("*.json")) + list(YAMNET_DIR.glob("*.json"))})
if not stems:
    print("No transcripts found. Run 06_transcribe.py first.")
    sys.exit(1)

print(f"Combining {len(stems)} video(s)...\n")
for stem in stems:
    combine(stem)
