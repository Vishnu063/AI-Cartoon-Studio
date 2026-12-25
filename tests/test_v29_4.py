"""Regression tests for AI Cartoon Studio V29.4 — Final Production Quality."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from v23_profiles import profile_bone_lengths
from v24_audio import detect_audio_stack
from v29_engine import _solve_scene_v29
from v29_4_engine import QUALITY_DEFAULTS_V29_4, V29_4_VERSION, cache_key_v29_4


class TestV294ProductionQuality(unittest.TestCase):
    def test_production_defaults_strictly_16_9_1080p30(self):
        prod = QUALITY_DEFAULTS_V29_4["production"]
        self.assertEqual(V29_4_VERSION, "v29.4")
        self.assertEqual((prod["width"], prod["height"], prod["fps"]), (1920, 1080, 30))
        self.assertAlmostEqual(prod["width"] / prod["height"], 16.0 / 9.0, places=5)
        self.assertEqual(prod["samples"], 8)

    def test_audio_stack_reports_kokoro_and_rhubarb(self):
        astack = detect_audio_stack()
        self.assertIn("voice_engine", astack)
        self.assertIn("lipsync_engine", astack)
        self.assertTrue(astack["kokoro"], f"Expected Kokoro ONNX available, got {astack}")
        self.assertTrue(astack["rhubarb"], f"Expected Rhubarb available, got {astack}")

    def test_worker_has_3point_lighting_and_layered_environment(self):
        wsrc = Path("v29_4_blender_worker.py").read_text(encoding="utf-8")
        self.assertIn("_setup_cinematic_3point_lighting_v29_4", wsrc)
        self.assertIn("V294_FillLight", wsrc)
        self.assertIn("V294_RimLight", wsrc)
        self.assertIn("_upgrade_railway_environment_v29_4", wsrc)
        self.assertIn("V294_FarBld_", wsrc)
        self.assertIn("V294_Bollard_", wsrc)
        self.assertIn("BLENDER_WORKBENCH", wsrc)
        self.assertIn("exposure = 0.12", wsrc)

    def test_30s_benchmark_solves_two_characters_with_planted_feet(self):
        sc = json.loads(Path("v29_4_bench_30s.json").read_text(encoding="utf-8"))
        self.assertEqual(float(sc["duration"]), 30.0)
        self.assertEqual(len(sc["cast"]), 2)
        profs, poses_all, _, _, vfx = _solve_scene_v29(sc, 900, 30, [], {})
        self.assertEqual(len(poses_all), 900)
        self.assertEqual(len(vfx["debris"]), 900)
        # Verify Max's entire 900-frame timeline keeps planted feet < 0.2 cm/frame during non-combat phases
        max_ps = [cp[0] for cp in poses_all]
        ah = profile_bone_lengths(profs[0])["ankle_height"]
        max_slide_cm = 0.0
        for fi in range(1, len(max_ps)):
            act0, act1 = max_ps[fi - 1]["action"], max_ps[fi]["action"]
            if act0 in ("punch", "kick", "dodge") or act1 in ("punch", "kick", "dodge"):
                continue
            for i in (0, 1):
                a0 = np.array(max_ps[fi - 1]["legs"][i][2], dtype=float)
                a1 = np.array(max_ps[fi]["legs"][i][2], dtype=float)
                if a0[2] <= ah + 0.005 and a1[2] <= ah + 0.005:
                    max_slide_cm = max(max_slide_cm, float(np.linalg.norm(a1[:2] - a0[:2])) * 100.0)
        self.assertLess(max_slide_cm, 0.2, f"V29.4 Max stance slide too high: {max_slide_cm:.4f} cm")

        k1 = cache_key_v29_4(sc, "production", {"renderer": "eevee", "samples": 8})
        k2 = cache_key_v29_4(sc, "production", {"renderer": "workbench", "samples": 8})
        self.assertNotEqual(k1, k2)


if __name__ == "__main__":
    unittest.main()
