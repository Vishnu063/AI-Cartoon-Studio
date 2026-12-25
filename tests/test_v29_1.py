"""Regression tests for AI Cartoon Studio V29.1 — Cinematic Quality & Bug Fixes."""
from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

from v27_camera import ENV_CAMERA_BOUNDS, clamp_camera_to_env
from v29_engine import V29_VERSION, validate_exported_mp4_v29
from v29_vfx import (
    _oriented_half_height,
    evaluate_shockwave_v29,
    shockwave_arrival_time_v29,
    simulate_debris_v29,
)


class TestV291Fixes(unittest.TestCase):
    def test_railway_yard_has_own_camera_bounds(self):
        """railway_yard must have dedicated bounds instead of silently inheriting rooftop."""
        self.assertIn("railway_yard", ENV_CAMERA_BOUNDS)
        self.assertNotEqual(ENV_CAMERA_BOUNDS["railway_yard"], ENV_CAMERA_BOUNDS["rooftop"])
        # aerial_wide at y=-7.8 and z=4.4 must NOT be clipped by rooftop's y_min=-6.2
        clamped = clamp_camera_to_env((0.0, -7.8, 6.2), "railway_yard")
        self.assertAlmostEqual(clamped[1], -7.8, places=4)
        self.assertAlmostEqual(clamped[2], 6.2, places=4)
        # Floor clamp still enforced
        self.assertGreaterEqual(clamp_camera_to_env((0.0, -2.0, -1.0), "railway_yard")[2], 0.50)

    def test_shockwave_opacity_fades_smoothly_and_syncs_debris_arrival(self):
        """Shockwave alpha must rise smoothly, fade smoothly to 0, and match debris arrival time."""
        sw_before = evaluate_shockwave_v29(7.1, pulse_time=7.2)
        sw_start = evaluate_shockwave_v29(7.24, pulse_time=7.2)
        sw_peak = evaluate_shockwave_v29(7.35, pulse_time=7.2)
        sw_late = evaluate_shockwave_v29(9.3, pulse_time=7.2)
        sw_after = evaluate_shockwave_v29(9.8, pulse_time=7.2)
        self.assertEqual(sw_before["alpha"], 0.0)
        self.assertGreater(sw_peak["alpha"], sw_start["alpha"] * 0.5)
        self.assertLess(sw_late["alpha"], sw_peak["alpha"])
        self.assertEqual(sw_after["alpha"], 0.0)

        # Verify shockwave_arrival_time_v29 is the exact inverse of evaluate_shockwave_v29 radius
        for dist in (0.6, 1.8, 3.4, 5.8):
            t_arr = shockwave_arrival_time_v29(dist, pulse_time=7.2, duration=2.4, max_radius=9.5)
            sw_at = evaluate_shockwave_v29(t_arr, pulse_time=7.2, duration=2.4, max_radius=9.5)
            self.assertAlmostEqual(sw_at["radius"], dist, places=2)

    def test_debris_oriented_bounds_and_sleep_settling(self):
        """Rotated crates must stay above z=0 and eventually settle cleanly with zero jitter."""
        dims = (0.52, 0.52, 0.52)
        props = [{"name": "CrateA", "pos": [2.2, 0.4, 0.26], "dims": dims, "radius": 0.26, "mass": 1.0}]
        hist = simulate_debris_v29(props, (1.0, 0.0, 0.8), pulse_time=0.5, total_frames=240, fps=30)
        for frame in hist:
            it = frame[0]
            h_min = _oriented_half_height(dims, it["rot"])
            self.assertGreaterEqual(it["pos"][2], h_min - 1e-3)
        # Final 10 frames should be settled identically (sleeping)
        tail_pos = [hist[i][0]["pos"] for i in range(-10, 0)]
        for p in tail_pos:
            self.assertEqual(p, tail_pos[0])

    def test_version_bumped_and_validator_rejects_corrupt_mp4(self):
        self.assertEqual(V29_VERSION, "v29.1")
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "corrupt.mp4"
            bad.write_bytes(b"not-a-valid-mp4")
            with self.assertRaises(RuntimeError):
                validate_exported_mp4_v29(bad, 1920, 1080, 30, 300)


if __name__ == "__main__":
    unittest.main()
