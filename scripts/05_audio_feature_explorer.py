# ─── 05 · Audio Feature Explorer ─────────────────────────────────────────────
#
# Loads a single WAV file and plots audio features across time:
#   - RMS energy per segment
#   - Talk density (fraction of segment containing speech)
#   - Normalized feature heatmap (RMS, flux, centroid, talk density, pitch var)
#
# Useful for manually inspecting what a video's audio looks like before
# committing to a full ML pipeline approach.
#
# USAGE:
#   Default (first WAV in data/raw-audio/):
#     python scripts/05_audio_feature_explorer.py
#
#   Specific file:
#     python scripts/05_audio_feature_explorer.py "007 - Forgniye part 6 Episode Two [Otx0OBxBvxw].wav"
# ─────────────────────────────────────────────────────────────────────────────

from pathlib import Path
import sys
import numpy as np
import librosa
import librosa.display
import matplotlib.pyplot as plt
import seaborn as sns

ROOT      = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "data" / "raw-audio"
FIG_DIR   = ROOT / "notebooks" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# Resolve target WAV
if len(sys.argv) > 1:
    wav_path = AUDIO_DIR / sys.argv[1]
else:
    wavs = sorted(AUDIO_DIR.glob("*.wav"))
    if not wavs:
        print(f"No WAV files found in {AUDIO_DIR}")
        sys.exit(1)
    wav_path = wavs[0]

print(f"Loading: {wav_path.name}")
audio, sr = librosa.load(str(wav_path), sr=22050, mono=True)

SEGMENT_SEC = 30
segment_len = SEGMENT_SEC * sr


def get_segments(audio, segment_len):
    n = len(audio) // segment_len
    return [audio[i * segment_len:(i + 1) * segment_len] for i in range(n)]


def extract_segment_features(seg, sr):
    hop = 512
    rms      = librosa.feature.rms(y=seg, hop_length=hop)[0]
    flux     = librosa.onset.onset_strength(y=seg, sr=sr, hop_length=hop)
    centroid = librosa.feature.spectral_centroid(y=seg, sr=sr, hop_length=hop)[0]

    non_silent    = librosa.effects.split(seg, top_db=25)
    voiced_samples = sum(e - s for s, e in non_silent)
    talk_density  = voiced_samples / len(seg)

    f0, voiced_flag, _ = librosa.pyin(
        seg,
        fmin=librosa.note_to_hz('C2'),
        fmax=librosa.note_to_hz('C7'),
        hop_length=hop
    )
    voiced_f0     = f0[voiced_flag]
    pitch_variance = np.var(voiced_f0) if len(voiced_f0) > 0 else 0.0

    return {
        'rms_mean':      np.mean(rms),
        'flux_mean':     np.mean(flux),
        'centroid_mean': np.mean(centroid),
        'talk_density':  talk_density,
        'pitch_variance': pitch_variance,
    }


segments     = get_segments(audio, segment_len)
feature_rows = [extract_segment_features(seg, sr) for seg in segments]
print(f"Total segments: {len(segments)}")

rms_per_segment      = np.array([r['rms_mean']       for r in feature_rows])
flux_per_segment     = np.array([r['flux_mean']       for r in feature_rows])
centroid_per_segment = np.array([r['centroid_mean']   for r in feature_rows])
talk_density_per_seg = np.array([r['talk_density']    for r in feature_rows])
pitch_var_per_segment = np.array([r['pitch_variance'] for r in feature_rows])


def minmax(arr):
    r = arr.max() - arr.min()
    return (arr - arr.min()) / r if r > 0 else arr


feature_matrix = np.array([
    minmax(rms_per_segment),
    minmax(flux_per_segment),
    minmax(centroid_per_segment),
    minmax(talk_density_per_seg),
    minmax(pitch_var_per_segment),
])

fig, axes = plt.subplots(3, 1, figsize=(20, 12))
times = np.linspace(0, len(audio) / sr / 60, len(rms_per_segment))

axes[0].plot(times, rms_per_segment, color='steelblue', linewidth=1.2)
axes[0].set_title("RMS Energy Per Segment")
axes[0].set_xlabel("Time (minutes)")
axes[0].set_ylabel("RMS")

axes[1].bar(times, talk_density_per_seg, width=0.8, color='mediumseagreen', alpha=0.7)
axes[1].set_title("Talk Density Per Segment")
axes[1].set_xlabel("Time (minutes)")
axes[1].set_ylabel("Fraction")

sns.heatmap(
    feature_matrix,
    ax=axes[2],
    yticklabels=['RMS', 'Flux', 'Centroid', 'Talk Density', 'Pitch Var'],
    xticklabels=[f"{int(i)}m" if i % 5 == 0 else "" for i in range(len(segments))],
    cmap='YlOrRd',
    linewidths=0.3,
)
axes[2].set_title("Normalized Feature Heatmap — All Segments")
axes[2].set_xlabel("Segment (30s each)")

plt.tight_layout()

out_fig = FIG_DIR / f"{wav_path.stem}_feature_overview.png"
plt.savefig(out_fig, dpi=150)
print(f"Saved: {out_fig}")
plt.show()
