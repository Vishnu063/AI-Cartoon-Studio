"""Regression tests for AI Cartoon Studio V29.2 — Fast CPU EEVEE Next Directional Cel Pipeline."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from v29_2_engine import (
    QUALITY_DEFAULTS_V29_2,
    V29_2_VERSION,
    build_blender_cmd_v29_2,
    cache_key_v29_2,
)
from v29_engine import _solve_scene_v29


class TestV292Pipeline(unittest.TestCase):
    def test_eevee_cmd_uses_xvfb_cpu_software_gl(self):
        cmd = build_blender_cmd_v29_2(Path("v29_2_blender_worker.py"), Path("job.json"), renderer="eevee", width=1920, height=1080)
        joined = " ".join(cmd)
        self.assertIn("LIBGL_ALWAYS_SOFTWARE=1", joined)
        self.assertIn("1920x1080x24", joined)
        cyc_cmd = build_blender_cmd_v29_2(Path("v29_2_blender_worker.py"), Path("job.json"), renderer="cycles")
        self.assertNotIn("xvfb-run", cyc_cmd)

    def test_production_defaults_strictly_16_9_1080p30(self):
        self.assertEqual(V29_2_VERSION, "v29.2")
        p = QUALITY_DEFAULTS_V29_2["production"]
        self.assertEqual((p["width"], p["height"], p["fps"]), (1920, 1080, 30))
        self.assertAlmostEqual(p["width"] / p["height"], 16.0 / 9.0, places=5)

    def test_benchmarks_a_and_b_solve_and_cache_isolated(self):
        for fn in ("v29_2_bench_a_movement_10s.json", "v29_2_bench_b_action_10s.json"):
            sc = json.loads(Path(fn).read_text(encoding="utf-8"))
            profs, poses, _, _, _ = _solve_scene_v29(sc, 300, 30, [], {})
            self.assertEqual(len(poses), 300)
            self.assertGreaterEqual(len(profs), 1)
            k_ev = cache_key_v29_2(sc, "production", {"renderer": "eevee", "samples": 4})
            k_cy = cache_key_v29_2(sc, "production", {"renderer": "cycles", "samples": 8})
            self.assertNotEqual(k_ev, k_cy)


if __name__ == "__main__":
    unittest.main()
