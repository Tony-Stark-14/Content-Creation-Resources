#!/usr/bin/env python3
"""Download public Instagram Reels from direct URLs or a discovery catalog with ffprobe & disk guards."""

import argparse
import json
import re
import shutil
import subprocess as sp
import sys
import time
from pathlib import Path
from urllib.parse import urlparse


def normalize_instagram_target(raw: str) -> dict:
    """Normalize an Instagram @handle, profile URL, or /reel|/p URL into a canonical record."""
    s = raw.strip()
    if not s:
        raise ValueError("Empty Instagram target")
    if s.startswith("@"):
        handle = s[1:].strip("/")
        return {"kind": "profile", "handle": handle, "url": f"https://www.instagram.com/{handle}/reels/"}
    if not s.startswith(("http://", "https://")):
        if "/" not in s and "." not in s:
            return {"kind": "profile", "handle": s, "url": f"https://www.instagram.com/{s}/reels/"}
        s = "https://" + s.lstrip("/")

    parsed = urlparse(s)
    parts = [p for p in parsed.path.split("/") if p]
    if not parts:
        raise ValueError(f"Unsupported Instagram URL: {raw}")

    if "reel" in parts or "reels" in parts or "p" in parts:
        for marker in ("reel", "reels", "p"):
            if marker in parts:
                idx = parts.index(marker)
                if idx + 1 < len(parts) and parts[idx + 1] != "reels":
                    code = parts[idx + 1]
                    kind_seg = "p" if marker == "p" else "reel"
                    return {"kind": "media", "id": code, "url": f"https://www.instagram.com/{kind_seg}/{code}/"}

    handle = parts[0].lstrip("@")
    return {"kind": "profile", "handle": handle, "url": f"https://www.instagram.com/{handle}/reels/"}


def build_format_selector(max_width: int = 1080) -> str:
    """Select video by width (not height) so vertical 9:16 Reels don't degrade to 360x640."""
    if max_width <= 0:
        raise ValueError("max_width must be positive")
    return f"bv*[width<={max_width}]+ba/b[width<={max_width}]/b"


def sanitize_slug(text: str, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return (slug[:max_len].strip("_") or "reel")


def free_space_mb(path: Path) -> float:
    target = path if path.exists() else path.parent
    while not target.exists() and target != target.parent:
        target = target.parent
    return shutil.disk_usage(target).free / (1024 * 1024)


def verify_mp4(path: Path) -> dict:
    """Confirm an MP4 contains valid video and audio streams via ffprobe."""
    out = sp.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)],
        text=True,
    )
    streams = json.loads(out).get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v or not a:
        raise RuntimeError(f"Missing video or audio stream in {path.name}")
    return {
        "video_codec": v.get("codec_name"),
        "audio_codec": a.get("codec_name"),
        "width": int(v.get("width", 0)),
        "height": int(v.get("height", 0)),
        "duration_s": round(float(v.get("duration") or a.get("duration") or 0), 2),
        "size_bytes": path.stat().st_size,
    }


def clean_partial_files(out_dir: Path, stem: str):
    for p in out_dir.glob(f"{stem}.*"):
        if p.suffix != ".mp4" or ".fdash" in p.name or p.name.endswith(".part"):
            p.unlink(missing_ok=True)


def load_entries(urls: list[str], catalog: Path | None, category: str | None, limit: int | None) -> list[dict]:
    entries = []
    if catalog:
        raw = json.loads(catalog.read_text(encoding="utf-8"))
        for item in raw:
            if category and item.get("category") and category.lower() not in item["category"].lower():
                continue
            norm = normalize_instagram_target(item["url"])
            if norm["kind"] != "media":
                raise ValueError(f"Catalog item is not a direct Reel/post URL: {item['url']}")
            entries.append(
                {
                    "url": norm["url"],
                    "id": item.get("id") or norm["id"],
                    "title": item.get("title") or norm["id"],
                    "category": item.get("category", ""),
                    "views": item.get("views", ""),
                    "summary": item.get("summary", ""),
                }
            )
    for raw_url in urls:
        norm = normalize_instagram_target(raw_url)
        if norm["kind"] != "media":
            raise ValueError(
                f"'{raw_url}' is a profile/channel, not a direct Reel URL. "
                "Inspect /reels/ first to build a catalog.json of media permalinks."
            )
        entries.append({"url": norm["url"], "id": norm["id"], "title": norm["id"], "category": "", "views": "", "summary": ""})

    if limit is not None and limit > 0:
        entries = entries[:limit]
    return entries


def write_index(out_dir: Path, results: list[dict], skipped: list[dict]):
    lines = ["# Downloaded Instagram Reels\n"]
    lines.append(f"Downloaded: **{len(results)}** | Skipped/Failed: **{len(skipped)}**\n")
    if results:
        lines.append("## Downloaded\n")
        lines.append("| # | File | Resolution | Duration | Size | Summary | URL |")
        lines.append("| :-: | :--- | :---: | :---: | :---: | :--- | :--- |")
        for r in results:
            size_mb = f"{r['size_bytes'] / (1024 * 1024):.1f} MB"
            res = f"{r['width']}x{r['height']}"
            lines.append(
                f"| {r['rank']} | `{r['file']}` | `{res}` | `{r['duration_s']}s` | `{size_mb}` | {r.get('summary') or '-'} | {r['url']} |"
            )
    if skipped:
        lines.append("\n## Skipped / Pending\n")
        for s in skipped:
            lines.append(f"- `{s['id']}` — {s['reason']} — {s['url']}")
    (out_dir / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / "manifest.json").write_text(
        json.dumps({"downloaded": results, "skipped": skipped}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def download_batch(
    entries: list[dict],
    out_dir: Path,
    max_width: int = 1080,
    min_free_mb: float = 150.0,
    sleep_s: float = 1.5,
) -> tuple[list[dict], list[dict]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    fmt = build_format_selector(max_width)
    downloaded, skipped = [], []
    consecutive_failures = 0

    for idx, entry in enumerate(entries, start=1):
        avail = free_space_mb(out_dir)
        if avail < min_free_mb:
            skipped.append(
                {
                    "id": entry["id"],
                    "url": entry["url"],
                    "reason": f"Low disk space ({avail:.1f} MB < {min_free_mb:.0f} MB guard)",
                }
            )
            for rem in entries[idx:]:
                skipped.append({"id": rem["id"], "url": rem["url"], "reason": "Skipped after low-disk stop"})
            break

        stem = f"{idx:02d}_{entry['id']}_{sanitize_slug(entry.get('title', entry['id']))}"
        out_tmpl = str(out_dir / f"{stem}.%(ext)s")
        target_mp4 = out_dir / f"{stem}.mp4"

        cmd = [
            sys.executable,
            "-m",
            "yt_dlp",
            "--no-warnings",
            "-q",
            "-f",
            fmt,
            "--merge-output-format",
            "mp4",
            "-o",
            out_tmpl,
            entry["url"],
        ]
        try:
            sp.run(cmd, check=True)
            if not target_mp4.exists():
                raise RuntimeError("Expected output MP4 missing after merge")
            meta = verify_mp4(target_mp4)
            downloaded.append(
                {
                    "rank": idx,
                    "id": entry["id"],
                    "file": target_mp4.name,
                    "url": entry["url"],
                    "summary": entry.get("summary", ""),
                    **meta,
                }
            )
            consecutive_failures = 0
        except Exception as exc:
            clean_partial_files(out_dir, stem)
            target_mp4.unlink(missing_ok=True)
            skipped.append({"id": entry["id"], "url": entry["url"], "reason": str(exc)})
            consecutive_failures += 1
            if consecutive_failures >= 3:
                for rem in entries[idx:]:
                    skipped.append({"id": rem["id"], "url": rem["url"], "reason": "Aborted after 3 consecutive errors"})
                break

        if idx < len(entries) and sleep_s > 0:
            time.sleep(sleep_s)

    write_index(out_dir, downloaded, skipped)
    return downloaded, skipped


def main():
    p = argparse.ArgumentParser(description="Download public Instagram Reels with resolution and disk guards.")
    p.add_argument("--url", nargs="*", default=[], help="Direct Instagram /reel/ or /p/ URLs")
    p.add_argument("--catalog", type=Path, help="JSON list of discovered media entries")
    p.add_argument("--category", help="Filter catalog entries by category substring")
    p.add_argument("--limit", type=int, help="Max number of items to download")
    p.add_argument("--out-dir", type=Path, default=Path.home() / "Downloads" / "ig_reels")
    p.add_argument("--max-width", type=int, default=1080, help="Max video width (720 or 1080)")
    p.add_argument("--min-free-mb", type=float, default=150.0, help="Stop before free disk drops below this MB")
    p.add_argument("--sleep", type=float, default=1.5, help="Seconds to pause between downloads")
    args = p.parse_args()

    entries = load_entries(args.url, args.catalog, args.category, args.limit)
    if not entries:
        raise SystemExit("No matching media URLs provided.")
    downloaded, skipped = download_batch(
        entries,
        args.out_dir.expanduser().resolve(),
        max_width=args.max_width,
        min_free_mb=args.min_free_mb,
        sleep_s=args.sleep,
    )
    print(f"Downloaded: {len(downloaded)}, Skipped: {len(skipped)} -> {args.out_dir}")


if __name__ == "__main__":
    main()
