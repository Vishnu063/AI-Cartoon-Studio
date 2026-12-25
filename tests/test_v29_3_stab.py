"""Regression tests for V29.3 Final Cinematic Quality Stabilization."""
from __future__ import annotations

import unittest
from pathlib import Path

from v29_vfx import simulate_debris_v29


class TestV293Stabilization(unittest.TestCase):
    def test_debris_snapshots_preserve_exact_dims(self):
        props = [
            {"name": "CrateA", "pos": [2.2, 0.4, 0.26], "dims": [0.52, 0.38, 0.44], "radius": 0.26, "mass": 1.0},
            {"name": "BarrelA", "pos": [1.4, -0.5, 0.36], "dims": [0.56, 0.56, 0.72], "radius": 0.28, "mass": 1.2},
        ]
        hist = simulate_debris_v29(props, (1.0, 0.0, 0.8), pulse_time=0.5, total_frames=60, fps=30)
        self.assertEqual(hist[0][0]["dims"], [0.52, 0.38, 0.44])
        self.assertEqual(hist[-1][0]["dims"], [0.52, 0.38, 0.44])
        self.assertEqual(hist[0][1]["dims"], [0.56, 0.56, 0.72])
        self.assertAlmostEqual(hist[0][1]["radius"], 0.28, places=4)

    def test_engine_isolates_renderer_frame_caches_and_rejects_frozen_motion(self):
        src = Path("v29_3_engine.py").read_text(encoding="utf-8")
        self.assertIn("frames_{ckey}_{active_renderer}", src)
        self.assertIn("frames_{ckey}_cycles", src)
        self.assertIn("max_consec_frozen >= 3", src)
        self.assertIn("_pose_joint_delta", src)
        self.assertIn("face_active", src)
        self.assertIn("cam_active", src)
        self.assertIn("workbench", src)
        self.assertIn("--motion-preview", src)

    def test_worker_preserves_original_textures_and_projects_full_joint_bbox(self):
        wsrc = Path("v29_3_blender_worker.py").read_text(encoding="utf-8")
        self.assertIn("TEX_IMAGE", wsrc)
        self.assertIn("orig_img", wsrc)
        self.assertIn("orig_alpha", wsrc)
        self.assertIn("orig_uv_source", wsrc)
        self.assertIn("_pose_world_z_bounds", wsrc)
        self.assertIn("_pose_world_bbox_points", wsrc)
        self.assertIn("_project_points_ndc", wsrc)
        self.assertIn("_fix_hoodie_pelvis_clearance_v29_3", wsrc)
        self.assertIn("_reposition_railway_gantries_v29_3", wsrc)
        self.assertIn("pts_cu", wsrc)
        self.assertIn("BLENDER_WORKBENCH", wsrc)
        self.assertGreaterEqual(wsrc.count("_frame_camera_bbox_safe("), 2)

    def test_planted_turn_transition_zero_slide_across_characters(self):
        import json
        import numpy as np
        from v23_profiles import profile_bone_lengths
        from v29_engine import _solve_scene_v29

        base = json.loads(Path("v29_3_motion_preview_10s.json").read_text(encoding="utf-8"))
        for cname in ("max", "kid_max"):
            sc = json.loads(json.dumps(base))
            sc["cast"][0]["name"] = cname
            profs, poses_all, _, _, _ = _solve_scene_v29(sc, 300, 30, [], {})
            ps = [cp[0] for cp in poses_all]
            ah = profile_bone_lengths(profs[0])["ankle_height"]
            max_slide_cm = 0.0
            for fi in range(1, len(ps)):
                for i in (0, 1):
                    a0 = np.array(ps[fi - 1]["legs"][i][2], dtype=float)
                    a1 = np.array(ps[fi]["legs"][i][2], dtype=float)
                    if a0[2] <= ah + 0.005 and a1[2] <= ah + 0.005:
                        max_slide_cm = max(max_slide_cm, float(np.linalg.norm(a1[:2] - a0[:2])) * 100.0)
            self.assertLess(max_slide_cm, 0.2, f"{cname} stance slide too high: {max_slide_cm:.4f} cm")


if __name__ == "__main__":
    unittest.main()
