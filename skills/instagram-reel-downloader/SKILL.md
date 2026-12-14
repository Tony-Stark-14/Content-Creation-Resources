---
name: instagram-reel-downloader
description: Download public Instagram Reels or post videos given an Instagram channel handle, profile URL, or direct Reel/post URL. Supports public /reels/ discovery with topic filtering (e.g., content creator tutorials or GitHub repo breakdowns), vertical resolution selection (1080p/720p), low-disk safety guards, ffprobe verification, and INDEX.md cataloging.
---

# Instagram Reel Downloader

Download public Instagram Reels or video posts from **any channel handle, profile URL, or direct Reel/post URL**, optionally filtering by topic or view count, and verify every downloaded MP4 cleanly.

## Core Rules & Access Boundaries

1. **Public & Authorized Access Only:** Never bypass login walls, rate limits, CAPTCHAs, or private profiles. If Instagram requires login to view a profile or post, stop and report what is blocked.
2. **Respectful Discovery First for Channels:** When given a channel name (`@handle`) or profile URL (`https://www.instagram.com/<handle>/`), delegate web inspection to the `browser` subagent first rather than scraping raw HTML with `curl`.
   - Always check `https://www.instagram.com/<handle>/reels/` — the `/reels/` tab exposes far more public Reels and view counts than the default profile grid.
   - Dismiss only normal public-view signup overlays (`Close` / `×`).
3. **Vertical 9:16 Format Rule (CRITICAL):** Instagram Reels store vertical dimensions (`1080×1920`, `720×1280`, `540×960`, `360×640`). Always constrain by **width** (`bv*[width<=720]+ba/b[width<=720]/b` or `bv*[width<=1080]+ba/b[width<=1080]/b`). Never filter by `height<=720`, which silently drops to blurry `360×640`!
4. **Disk-Space Safety Guard:** Check free space before every download (`--min-free-mb`, default `150` MB on APFS/macOS). Clean leftover `.part`/`.fdash*` fragments on error, stop cleanly before filling the disk, and log downloaded vs remaining items in `INDEX.md`.
5. **Stream Verification:** Verify every downloaded `.mp4` with `ffprobe` to ensure both video and audio streams are intact.

## Workflow by Input Type

### Case A — Direct Reel or Post URL(s)
Examples: `https://www.instagram.com/reel/<id>/`, `https://www.instagram.com/p/<id>/`

1. Run `scripts/download_reels.py` directly with `--url`:
   ```bash
   python3 scripts/download_reels.py \
     --url "https://www.instagram.com/reel/DfPiDsszE-b/" \
     --out-dir "$HOME/Downloads/ig_reels" \
     --max-width 1080
   ```
2. Inspect the generated `manifest.json` and `INDEX.md` and verify `ffprobe` output.

### Case B — Channel Handle or Profile URL
Examples: `@dan.ai.telugu`, `https://www.instagram.com/dan.ai.telugu/`

1. **Discover Public Reels (`browser` subagent):**
   - Open `https://www.instagram.com/<handle>/reels/`.
   - Dismiss any dismissible modal and scroll to collect public permalinks (`/reel/<id>/` or `/p/<id>/`), cover text, view counts, dates, and captions/topics.
   - If the user asks for a specific topic (e.g., *"videos that help content creators"*, *"GitHub repos for web coders"*, *"top 5 by views"*), classify and rank matches so the highest-value items download first.
2. **Save Discovery Catalog (`catalog.json`):**
   Write a JSON list of entries:
   ```json
   [
     {
       "url": "https://www.instagram.com/reel/DfPiDsszE-b/",
       "id": "DfPiDsszE-b",
       "title": "claude_ai_reels_6_steps",
       "category": "content-creator",
       "views": "292k",
       "summary": "6-step Claude Reels workflow"
     }
   ]
   ```
3. **Download & Verify:**
   ```bash
   python3 scripts/download_reels.py \
     --catalog catalog.json \
     --category content-creator \
     --out-dir "$HOME/Downloads/dan_ai_telugu_reels" \
     --max-width 720 \
     --min-free-mb 150
   ```
   - Use `--max-width 1080` when plenty of disk space is available, or `--max-width 720` (~35–45% smaller while keeping crisp readable UI text) when downloading large batches or on tight storage.
4. **Report Results Honestly:**
   - Report the exact folder path, verified file count, resolutions/durations/sizes from `manifest.json`, and any items skipped due to login gates or low disk space.

## Prerequisites
- Python 3.10+ with `yt-dlp` (`python3 -m pip install yt-dlp`)
- `ffmpeg` and `ffprobe` on `PATH`
