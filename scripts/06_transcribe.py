# ─── 06 · Transcribe + Audio Event Detection ─────────────────────────────────
#
# Runs two models on each WAV file and saves their outputs separately:
#
#   Whisper large-v3  → data/transcripts/whisper/{stem}.json
#     Word-level timestamped transcript, captures speech and reactions.
#
#   YAMNet            → data/transcripts/yamnet/{stem}.json
#     Audio event detection (laughter, applause, shouting, etc.)
#     trained on Google's AudioSet — 521 classes, ~0.5s resolution.
#
# Both outputs are independent — if one finishes first it saves immediately.
# Already-completed files are skipped so it's safe to interrupt and resume.
#
# USAGE:
#   Process all WAVs in data/raw-audio/:
#     python scripts/06_transcribe.py
#
#   Process a single file:
#     python scripts/06_transcribe.py --file "001 - Forgniye part 1.wav"
#
# Requires:
#   pip install faster-whisper tensorflow tensorflow-hub librosa
# ─────────────────────────────────────────────────────────────────────────────

from pathlib import Path
import json
import argparse
import time
import numpy as np

ROOT        = Path(__file__).resolve().parent.parent
AUDIO_DIR   = ROOT / "data" / "raw-audio"
WHISPER_DIR = ROOT / "data" / "transcripts" / "whisper"
YAMNET_DIR  = ROOT / "data" / "transcripts" / "yamnet"
WHISPER_DIR.mkdir(parents=True, exist_ok=True)
YAMNET_DIR.mkdir(parents=True, exist_ok=True)

YAMNET_URL       = "https://tfhub.dev/google/yamnet/1"
YAMNET_HOP_S     = 0.48          # seconds between YAMNet frames
YAMNET_SR        = 16000         # YAMNet requires 16kHz
LAUGHTER_CLASSES = {             # AudioSet class names to flag
    "Laughter", "Chuckle, snort", "Baby laughter", "Giggle",
    "Crowd", "Cheering", "Screaming", "Shout",
}
MIN_SCORE = 0.10                 # minimum confidence to save an event

parser = argparse.ArgumentParser()
parser.add_argument("--file", type=str, default=None)
parser.add_argument("--whisper-only", action="store_true")
parser.add_argument("--yamnet-only",  action="store_true")
args = parser.parse_args()

wav_files = (
    [AUDIO_DIR / args.file] if args.file
    else sorted(AUDIO_DIR.glob("*.wav"))
)
if not wav_files:
    print(f"No WAV files found in {AUDIO_DIR}")
    raise SystemExit(1)

run_whisper = not args.yamnet_only
run_yamnet  = not args.whisper_only

# ─── Load models ──────────────────────────────────────────────────────────────

if run_whisper:
    from faster_whisper import WhisperModel
    print("Loading Whisper large-v3 (cuda, int8)...")
    whisper = WhisperModel("large-v3", device="cuda", compute_type="int8")
    print("Whisper ready.\n")

if run_yamnet:
    import tensorflow_hub as hub
    import librosa
    print("Loading YAMNet...")
    yamnet       = hub.load(YAMNET_URL)
    import csv
    class_map_path = yamnet.class_map_path().numpy().decode("utf-8")
    with open(class_map_path) as f:
        class_names = [row["display_name"] for row in csv.DictReader(f)]
    print(f"YAMNet ready — {len(class_names)} classes.\n")


# ─── Processing functions ─────────────────────────────────────────────────────

def run_whisper_on(wav_path, out_path):
    t0 = time.time()
    segments_gen, info = whisper.transcribe(
        str(wav_path),
        language="en",
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
    )
    segments = []
    for seg in segments_gen:
        words = [
            {"word": w.word, "start": round(w.start, 3),
             "end": round(w.end, 3), "probability": round(w.probability, 4)}
            for w in (seg.words or [])
        ]
        segments.append({
            "start": round(seg.start, 3),
            "end":   round(seg.end, 3),
            "text":  seg.text,
            "words": words,
        })

    elapsed = time.time() - t0
    result  = {
        "source":   wav_path.name,
        "language": info.language,
        "duration": round(info.duration, 2),
        "segments": segments,
    }
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    ratio = info.duration / elapsed if elapsed > 0 else 0
    print(f"  Whisper ✓  {len(segments)} segments  {info.duration/60:.1f} min audio "
          f"in {elapsed/60:.1f} min  ({ratio:.1f}x realtime)")


def run_yamnet_on(wav_path, out_path):
    import tensorflow as tf

    t0 = time.time()
    audio, _ = librosa.load(str(wav_path), sr=YAMNET_SR, mono=True)
    waveform  = tf.constant(audio, dtype=tf.float32)

    scores, _, _ = yamnet(waveform)
    scores_np    = scores.numpy()                    # (num_frames, 521)
    num_frames   = scores_np.shape[0]
    duration_s   = len(audio) / YAMNET_SR

    events = []
    for frame_idx in range(num_frames):
        t = round(frame_idx * YAMNET_HOP_S, 3)
        frame_scores = scores_np[frame_idx]

        for cls_name in LAUGHTER_CLASSES:
            if cls_name not in class_names:
                continue
            idx   = class_names.index(cls_name)
            score = float(frame_scores[idx])
            if score >= MIN_SCORE:
                events.append({
                    "time":  t,
                    "class": cls_name,
                    "score": round(score, 4),
                })

    events.sort(key=lambda e: e["time"])
    elapsed = time.time() - t0

    result = {
        "source":      wav_path.name,
        "duration":    round(duration_s, 2),
        "frame_hop_s": YAMNET_HOP_S,
        "min_score":   MIN_SCORE,
        "events":      events,
    }
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    laugh_count = sum(1 for e in events if e["class"] == "Laughter")
    print(f"  YAMNet  ✓  {len(events)} events  ({laugh_count} laughter)  "
          f"in {elapsed:.1f}s")


# ─── Main loop ────────────────────────────────────────────────────────────────

print(f"Processing {len(wav_files)} file(s).\n")

for wav_path in wav_files:
    whisper_out = WHISPER_DIR / f"{wav_path.stem}.json"
    yamnet_out  = YAMNET_DIR  / f"{wav_path.stem}.json"

    whisper_done = whisper_out.exists()
    yamnet_done  = yamnet_out.exists()

    if (not run_whisper or whisper_done) and (not run_yamnet or yamnet_done):
        print(f"[skip] {wav_path.name}")
        continue

    print(f"[{wav_path.name}]")

    if run_whisper:
        if whisper_done:
            print("  Whisper ✓  (already done)")
        else:
            run_whisper_on(wav_path, whisper_out)

    if run_yamnet:
        if yamnet_done:
            print("  YAMNet  ✓  (already done)")
        else:
            run_yamnet_on(wav_path, yamnet_out)

    print()

print("Done.")
