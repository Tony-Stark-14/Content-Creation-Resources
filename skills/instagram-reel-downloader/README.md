# Instagram Reel Downloader

A reusable agent skill and CLI helper for downloading public Instagram Reels or video posts from **any channel handle, profile URL, or direct Reel/post URL**, with topic filtering, vertical-resolution selection, APFS-safe disk guards, and `ffprobe` verification.

## Features
- **Flexible Inputs:** Handles `@channel`, `https://www.instagram.com/<handle>/`, `.../reels/`, and single `/reel/<id>/` or `/p/<id>/` permalinks.
- **Topic-Filtered Channel Batching:** Pairs browser discovery on `/reels/` with a structured `catalog.json` so you can download only matching themes (e.g. `content-creator`, `github-repos`) ranked by views.
- **Vertical 9:16 Quality Guard:** Filters by `width<=1080` or `width<=720` instead of `height<=720` (which otherwise drops vertical `720×1280` Reels down to blurry `360×640`).
- **Low-Disk Safety & Clean Recovery:** Checks free space before every download (`--min-free-mb`), cleans orphaned `.part`/`.fdash*` files on failure, and writes `INDEX.md` + `manifest.json` summarizing downloaded and skipped videos.
- **Automated Verification:** Runs `ffprobe` on every completed MP4 to verify video + audio streams, dimensions, and duration.

## Quick Start

```bash
pip install yt-dlp
# Requires ffmpeg and ffprobe on PATH
```

### Download a single Reel
```bash
python3 scripts/download_reels.py \
  --url "https://www.instagram.com/reel/DfPiDsszE-b/" \
  --out-dir ~/Downloads/ig_reels
```

### Download a filtered channel batch (`catalog.json`)
```bash
python3 scripts/download_reels.py \
  --catalog catalog.json \
  --category content-creator \
  --max-width 720 \
  --min-free-mb 150 \
  --out-dir ~/Downloads/creator_reels
```

## Files
- [SKILL.md](SKILL.md) — Agent workflow, access rules, `/reels/` discovery SOP, and format guards
- [agents/openai.yaml](agents/openai.yaml) — Agent UI metadata
- [scripts/download_reels.py](scripts/download_reels.py) — Portable downloader with disk guard, `ffprobe` check, and `INDEX.md` generator
- [scripts/test_download_reels.py](scripts/test_download_reels.py) — Unit tests for URL normalization, format selectors, filtering, and disk-space guards
