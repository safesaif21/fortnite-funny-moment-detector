# Fortnite Funny Moment Detector

An end-to-end machine learning pipeline to automatically detect and compile funny moments from a Fortnite YouTube playlist.

## Project Goal

Given ~200 hours of Fortnite gameplay footage, automatically identify timestamps where funny moments occur (laughter, reactions, unexpected events) and produce a highlight compilation video.

## Pipeline Overview

```
YouTube Playlist
      ↓
01_download_playlist.py     — Download all videos at highest quality (MKV)
03_process_tba.py           — Integrate age-restricted / deleted videos
      ↓
04_extract_audio.py         — Extract mono 22050Hz WAV from each MKV
      ↓
06_transcribe.py            — Whisper large-v3 transcription with timestamps
                              (captures [laughter], profanity, reactions)
      ↓
ML Classification           — Label funny moments, train classifier
      ↓
Auto-edit compilation       — Cut and compile flagged timestamps
```

## Project Structure

```
fortnite-funny-moment-detector/
├── data/
│   ├── manifests/           # CSV manifests tracking all 186 videos
│   ├── raw-audio/           # Extracted WAV files (22050Hz mono)
│   └── transcripts/         # Whisper JSON output (timestamps + text)
├── docs/
│   ├── fortnite_funny_moments_plan.docx
│   └── progress_notes.txt
├── notebooks/
│   ├── 01-initial-data-collector-cleaning.ipynb
│   ├── 02-audio-exploration.ipynb
│   └── figures/
├── scripts/
│   ├── 01_download_playlist.py      # Download full playlist via yt-dlp
│   ├── 02_download_single.py        # Download a single video by URL
│   ├── 03_process_tba.py            # Remux & rename age-restricted MP4s
│   ├── 04_extract_audio.py          # Batch MKV → WAV extraction
│   └── 05_audio_feature_explorer.py # Visualize audio features for a video
└── youtube_cookies.txt              # YouTube session cookies (not committed)
```

## Dataset

- **186 videos** spanning 2022–2026
- ~200 hours of gameplay footage
- ~300 GB stored on local drive at highest available quality (4K/1080p MKV)
- 10 age-restricted videos integrated manually via `03_process_tba.py`
- 1 deleted video recovered via screen capture of YouTube Studio preview

## Setup

```bash
pip install yt-dlp faster-whisper librosa matplotlib seaborn pandas
```

Node.js is required for yt-dlp's YouTube n-parameter challenge solver.

## Running the Pipeline

```bash
# 1. Extract audio from all downloaded videos
python scripts/04_extract_audio.py

# 2. Transcribe (coming soon)
python scripts/06_transcribe.py

# 3. Explore audio features for a specific video
python scripts/05_audio_feature_explorer.py "001 - Forgniye part 1 [BuBPlDunP3Y].wav"
```
