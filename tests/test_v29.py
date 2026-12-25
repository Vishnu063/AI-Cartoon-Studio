"""Regression tests for AI Cartoon Studio V29 — Hybrid Cinematic Engine."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from v29_engine import QUALITY_DEFAULTS_V29, cache_key_v29, _solve_scene_v29
from v29_vfx import (
    composite_hybrid_vfx_v29,
    evaluate_energy_motes_v29,
    evaluate_energy_source_v29,
    evaluate_shockwave_v29,
    simulate_debris_v29,
)


class TestV29HybridEngine(unittest.TestCase):
    def test_energy_source_and_shockwave_curves(self):
        e_pre = evaluate_energy_source_v29(1.0, pulse_time=7.2, discover_time=4.0)
        e_disc = evaluate_energy_source_v29(5.6, pulse_time=7.2, discover_time=4.0)
        e_peak = evaluate_energy_source_v29(7.32, pulse_time=7.2, discover_time=4.0)
        self.assertGreater(e_disc["light_energy"], e_pre["light_energy"])
        self.assertGreater(e_peak["light_energy"], e_disc["light_energy"])

        sw_pre = evaluate_shockwave_v29(6.5, pulse_time=7.2)
        sw_mid = evaluate_shockwave_v29(7.8, pulse_time=7.2)
        sw_late = evaluate_shockwave_v29(8.8, pulse_time=7.2)
        self.assertFalse(sw_pre["active"])
        self.assertTrue(sw_mid["active"] and sw_late["active"])
        self.assertGreater(sw_late["radius"], sw_mid["radius"])

    def test_deterministic_debris_physics_and_ground_clamp(self):
        props = [
            {"name": "CrateA", "pos": [1.8, 0.8, 0.28], "radius": 0.28, "mass": 1.0},
            {"name": "BarrelB", "pos": [2.9, -0.6, 0.34], "radius": 0.34, "mass": 1.4},
        ]
        h1 = simulate_debris_v29(props, (1.2, 0.0, 0.85), pulse_time=1.0, total_frames=90, fps=30)
        h2 = simulate_debris_v29(props, (1.2, 0.0, 0.85), pulse_time=1.0, total_frames=90, fps=30)
        self.assertEqual(h1, h2)
        # Props must move outward after pulse and never penetrate below their radius
        dx = h1[-1][0]["pos"][0] - h1[0][0]["pos"][0]
        self.assertGreater(dx, 0.15)
        for frame in h1:
            for item, src in zip(frame, props):
                self.assertGreaterEqual(item["pos"][2], src["radius"] - 1e-4)

    def test_motes_and_post_vfx_preserve_shape(self):
        pts = evaluate_energy_motes_v29(5.0, (1.2, 0.0, 0.85), count=8, pulse_time=7.2)
        self.assertEqual(len(pts), 8)
        img = np.full((180, 320, 3), 90, dtype=np.uint8)
        same = composite_hybrid_vfx_v29(img, t=2.0, pulse_time=7.2, speed_lines_strength=0.0)
        self.assertEqual(same.shape, img.shape)
        flashed = composite_hybrid_vfx_v29(img, t=7.25, pulse_time=7.2, speed_lines_strength=0.25)
        self.assertEqual(flashed.shape, img.shape)
        self.assertGreater(float(flashed.mean()), float(img.mean()))

    def test_production_defaults_strictly_16_9_1080p30_and_railway_benchmark(self):
        prod = QUALITY_DEFAULTS_V29["production"]
        self.assertEqual((prod["width"], prod["height"], prod["fps"]), (1920, 1080, 30))
        self.assertAlmostEqual(prod["width"] / prod["height"], 16.0 / 9.0, places=5)

        bench_path = Path("v29_bench_railway_15s.json")
        if bench_path.is_file():
            sc = json.loads(bench_path.read_text(encoding="utf-8"))
            self.assertEqual(sc["environment"], "railway_yard")
            self.assertEqual(float(sc["duration"]), 15.0)
            profs, poses, _, _, vfx = _solve_scene_v29(sc, 450, 30, [], {})
            self.assertEqual(len(profs), 1)
            self.assertEqual(len(poses), 450)
            self.assertEqual(len(vfx["debris"]), 450)
            k1 = cache_key_v29(sc, "production", {"samples": 16, "fps": 30})
            k2 = cache_key_v29(sc, "production", {"samples": 16, "fps": 60})
            self.assertNotEqual(k1, k2)


if __name__ == "__main__":
    unittest.main()
