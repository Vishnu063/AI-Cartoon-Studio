"""Regression tests for AI Cartoon Studio V29.3 — Visual Perfection & Baked Textures."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from v29_3_engine import QUALITY_DEFAULTS_V29_3, V29_3_VERSION, cache_key_v29_3
from v29_3_textures import ensure_texture_cache_v29_3
from v29_engine import _solve_scene_v29


class TestV293VisualPerfection(unittest.TestCase):
    def test_cached_seamless_textures_generated_and_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1 = ensure_texture_cache_v29_3(Path(tmp))
            self.assertIn("fabric_white", p1)
            self.assertIn("gravel", p1)
            with Image.open(p1["fabric_white"]) as im:
                self.assertEqual(im.size, (256, 256))
            mt0 = Path(p1["gravel"]).stat().st_mtime_ns
            p2 = ensure_texture_cache_v29_3(Path(tmp))
            self.assertEqual(p1, p2)
            self.assertEqual(Path(p2["gravel"]).stat().st_mtime_ns, mt0)

    def test_production_defaults_and_cache_key(self):
        self.assertEqual(V29_3_VERSION, "v29.3")
        prod = QUALITY_DEFAULTS_V29_3["production"]
        self.assertEqual((prod["width"], prod["height"], prod["fps"]), (1920, 1080, 30))
        self.assertAlmostEqual(prod["width"] / prod["height"], 16.0 / 9.0, places=5)
        sc = {"id": "t", "environment": "street", "duration": 2.0}
        self.assertEqual(cache_key_v29_3(sc, "production", {"samples": 2}), cache_key_v29_3(sc, "production", {"samples": 2}))
        self.assertNotEqual(cache_key_v29_3(sc, "production", {"samples": 2}), cache_key_v29_3(sc, "preview", {"samples": 2}))

    def test_motion_consistent_across_fps_24_30_60(self):
        sc = json.loads(Path("v29_2_bench_a_movement_10s.json").read_text(encoding="utf-8"))
        _, p24, _, _, _ = _solve_scene_v29(sc, 240, 24, [], {})
        _, p30, _, _, _ = _solve_scene_v29(sc, 300, 30, [], {})
        _, p60, _, _, _ = _solve_scene_v29(sc, 600, 60, [], {})
        # Compare root X at t=5.0s across 24, 30, and 60 FPS
        x24 = float(p24[120][0]["root"][0])
        x30 = float(p30[150][0]["root"][0])
        x60 = float(p60[300][0]["root"][0])
        self.assertAlmostEqual(x24, x30, delta=0.08)
        self.assertAlmostEqual(x30, x60, delta=0.08)


if __name__ == "__main__":
    unittest.main()
