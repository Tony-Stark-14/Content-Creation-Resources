import json
import tempfile
import unittest
from pathlib import Path

from download_reels import (
    build_format_selector,
    load_entries,
    normalize_instagram_target,
    sanitize_slug,
    download_batch,
)


class TestInstagramReelDownloader(unittest.TestCase):
    def test_normalize_handle_and_urls(self):
        self.assertEqual(
            normalize_instagram_target("@dan.ai.telugu"),
            {"kind": "profile", "handle": "dan.ai.telugu", "url": "https://www.instagram.com/dan.ai.telugu/reels/"},
        )
        self.assertEqual(
            normalize_instagram_target("https://www.instagram.com/dan.ai.telugu/"),
            {"kind": "profile", "handle": "dan.ai.telugu", "url": "https://www.instagram.com/dan.ai.telugu/reels/"},
        )
        self.assertEqual(
            normalize_instagram_target("https://www.instagram.com/p/DfPiDsszE-b/"),
            {"kind": "media", "id": "DfPiDsszE-b", "url": "https://www.instagram.com/p/DfPiDsszE-b/"},
        )
        self.assertEqual(
            normalize_instagram_target("https://www.instagram.com/dan.ai.telugu/reel/Dguy4_Shfho/"),
            {"kind": "media", "id": "Dguy4_Shfho", "url": "https://www.instagram.com/reel/Dguy4_Shfho/"},
        )

    def test_vertical_format_selector_uses_width_not_height(self):
        sel = build_format_selector(720)
        self.assertIn("width<=720", sel)
        self.assertNotIn("height<=", sel)

    def test_slug_and_catalog_filter(self):
        self.assertEqual(sanitize_slug("6 Steps: Claude AI Reels!"), "6_steps_claude_ai_reels")
        with tempfile.TemporaryDirectory() as tmp:
            cat = Path(tmp) / "catalog.json"
            cat.write_text(
                json.dumps(
                    [
                        {"url": "https://www.instagram.com/reel/AAA/", "category": "content-creator", "title": "Creator Flow"},
                        {"url": "https://www.instagram.com/reel/BBB/", "category": "gaming", "title": "Game Clip"},
                    ]
                ),
                encoding="utf-8",
            )
            entries = load_entries([], cat, "content-creator", None)
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["id"], "AAA")

    def test_low_disk_guard_stops_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            entries = [{"url": "https://www.instagram.com/reel/AAA/", "id": "AAA", "title": "Test"}]
            # Impossible min_free_mb threshold triggers low-disk stop before calling yt-dlp
            downloaded, skipped = download_batch(entries, out_dir, min_free_mb=10_000_000.0)
            self.assertEqual(downloaded, [])
            self.assertEqual(len(skipped), 1)
            self.assertIn("Low disk space", skipped[0]["reason"])
            self.assertTrue((out_dir / "INDEX.md").exists())


if __name__ == "__main__":
    unittest.main()
