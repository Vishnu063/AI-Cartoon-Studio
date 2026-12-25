"""Automated regression tests for AI Cartoon Studio V25 (including all 7 fixed V24 defects)."""
import math
import tempfile
import unittest
from pathlib import Path

from v23_profiles import get_profile
from v24_audio import synth_dialogue_once
from v24_camera import build_shot_timeline, validate_shot_timeline
from v25_engine import cache_key_v25, find_blender
from v25_motion import compute_segment_states, evaluate_actor_timeline_v25


class V25RegressionTests(unittest.TestCase):
    def test_defect1_and_2_continuous_position_and_rotation_after_turn(self):
        tl = [
            {"action": "walk", "start": 0.0, "end": 4.0, "walk_range": [-1.5, 1.2]},
            {"action": "turn_around", "start": 4.0, "end": 6.0, "angle": math.pi},
            {"action": "idle_calm", "start": 6.0, "end": 9.0},
        ]
        states = compute_segment_states(tl, -1.5, 0.0, 0.0)
        # Turn starts exactly where walk ended (NO position reset!)
        self.assertAlmostEqual(states[1]["x0"], 1.2, places=4)
        self.assertAlmostEqual(states[2]["x0"], 1.2, places=4)
        # Yaw persists after turn_around into idle_calm (NO rotation reset!)
        self.assertAlmostEqual(states[2]["yaw0"], math.pi, places=4)

        p = get_profile("max")
        pose_after = evaluate_actor_timeline_v25(p, states, 7.5, "confidence", "X", False, 0.0)
        self.assertAlmostEqual(float(pose_after["root"][0]), 1.2, places=3)
        self.assertAlmostEqual(abs(float(pose_after["yaw"]) - math.pi), 0.30, places=2)  # 3/4 offset preserved around pi

    def test_defect3_smooth_pose_blending_eliminates_snap(self):
        tl = [
            {"action": "walk", "start": 0.0, "end": 3.0, "walk_range": [-1.0, 1.0]},
            {"action": "celebrate", "start": 3.0, "end": 6.0},
        ]
        states = compute_segment_states(tl, -1.0, 0.0, 0.0)
        p = get_profile("max")
        p_before = evaluate_actor_timeline_v25(p, states, 2.99, "happiness", "X", False, 0.0)
        p_start = evaluate_actor_timeline_v25(p, states, 3.01, "happiness", "X", False, 0.0)
        hand_jump = float(abs(p_start["arms"][0][2][2] - p_before["arms"][0][2][2]))
        self.assertLess(hand_jump, 0.12)  # smooth cross-fade instead of abrupt snap!

    def test_defect4_shot_timeline_strictly_valid(self):
        bad_shots = [
            {"start": 5.0, "end": 2.0, "type": "wide_est"},  # reversed!
            {"start": -1.0, "end": 3.0, "type": "low_hero"},
            {"start": 3.0, "end": 3.0, "type": "medium_3q"},  # zero length!
            {"start": 7.0, "end": 12.0, "type": "closeup_speaker"},  # past duration!
        ]
        fixed = validate_shot_timeline(bad_shots, 10.0)
        self.assertEqual(fixed[0]["start"], 0.0)
        self.assertEqual(fixed[-1]["end"], 10.0)
        for i, sh in enumerate(fixed):
            self.assertLess(sh["start"], sh["end"])
            if i > 0:
                self.assertGreaterEqual(sh["start"], fixed[i - 1]["end"])

    def test_defect5_single_pass_dialogue_synth_count(self):
        sc = {"id": "t5", "duration": 6.0, "dialogue": [{"speaker": "max", "text": "Hello world.", "start": 0.5}]}
        with tempfile.TemporaryDirectory() as td:
            b = synth_dialogue_once(sc, 24, Path(td))
            self.assertEqual(b["synth_calls"], 1)
            self.assertEqual(len(b["dialogue"]), 1)

    def test_defect6_complete_cache_key_invalidation(self):
        sc = {"id": "s1", "environment": "rooftop"}
        k_vtk = cache_key_v25(sc, "draft", "vtk", {"samples": 1})
        k_bl = cache_key_v25(sc, "draft", "blender", {"samples": 8})
        k_bl2 = cache_key_v25(sc, "draft", "blender", {"samples": 16})
        self.assertNotEqual(k_vtk, k_bl)
        self.assertNotEqual(k_bl, k_bl2)

    def test_defect7_blender_installed_and_real(self):
        self.assertIsNotNone(find_blender(), "Blender 4.x must be installed for V25 backend")


if __name__ == "__main__":
    unittest.main()
