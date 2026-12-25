"""Automated regression tests for AI Cartoon Studio V25 (motion, skinning, cache, and audio)."""
import json
import math
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from v23_profiles import get_profile, profile_bone_lengths
from v24_audio import synth_dialogue_once
from v24_camera import validate_shot_timeline
from v25_engine import cache_key_v25, find_blender
from v25_motion import blend_poses_v25, compute_segment_states, evaluate_actor_timeline_v25


class V25RegressionTests(unittest.TestCase):
    def test_defect1_and_2_continuous_position_and_rotation_after_turn(self):
        tl = [
            {"action": "walk", "start": 0.0, "end": 4.0, "walk_range": [-1.5, 1.2]},
            {"action": "turn_around", "start": 4.0, "end": 6.0, "angle": math.pi},
            {"action": "idle_calm", "start": 6.0, "end": 9.0},
        ]
        states = compute_segment_states(tl, -1.5, 0.0, 0.0)
        self.assertAlmostEqual(states[1]["x0"], 1.2, places=4)
        self.assertAlmostEqual(states[2]["x0"], 1.2, places=4)
        self.assertAlmostEqual(states[2]["yaw0"], math.pi, places=4)

        p = get_profile("max")
        pose_after = evaluate_actor_timeline_v25(p, states, 7.5, "confidence", "X", False, 0.0)
        self.assertAlmostEqual(float(pose_after["root"][0]), 1.2, places=3)
        self.assertAlmostEqual(abs(float(pose_after["yaw"]) - math.pi), 0.30, places=2)

    def test_walk_turn_90_walk_continuous_2d_heading(self):
        """Walk along +X, turn +90 deg toward +Y, then walk forward along +Y with zero jump."""
        tl = [
            {"action": "walk", "start": 0.0, "end": 2.0, "walk_range": [-1.0, 0.6]},
            {"action": "turn_around", "start": 2.0, "end": 3.0, "angle": math.pi / 2.0},
            {"action": "walk", "start": 3.0, "end": 5.0},
        ]
        states = compute_segment_states(tl, -1.0, 0.0, 0.0)
        self.assertAlmostEqual(states[1]["x0"], 0.6, places=4)
        self.assertAlmostEqual(states[1]["y0"], 0.0, places=4)
        self.assertAlmostEqual(states[2]["x0"], 0.6, places=4)
        self.assertAlmostEqual(states[2]["y0"], 0.0, places=4)
        self.assertAlmostEqual(states[2]["yaw0"], math.pi / 2.0, places=4)

        p = get_profile("max")
        prev_root = None
        for fi in range(0, 5 * 30):
            t = fi / 30.0
            pose = evaluate_actor_timeline_v25(p, states, t, "neutral", "X", False, 0.0)
            r = np.array(pose["root"], dtype=float)
            if prev_root is not None:
                step = float(np.linalg.norm(r[:2] - prev_root[:2]))
                self.assertLess(step, 0.12, f"Teleport jump at t={t:.3f}s: {step:.4f}m")
            prev_root = r

        end_pose = evaluate_actor_timeline_v25(p, states, 4.95, "neutral", "X", False, 0.0)
        self.assertAlmostEqual(float(end_pose["root"][0]), 0.6, places=2)
        self.assertGreater(float(end_pose["root"][1]), 1.0, "Expected forward motion along +Y after 90-deg turn")

    def test_custom_turn_angles_rotate_every_joint_and_foot_dir(self):
        p = get_profile("max")
        for ang in (math.pi / 4.0, math.pi / 2.0, 3.0 * math.pi / 4.0, math.pi):
            tl = [
                {"action": "idle_calm", "start": 0.0, "end": 0.5},
                {"action": "turn_around", "start": 0.5, "end": 1.5, "angle": ang},
                {"action": "idle_calm", "start": 1.5, "end": 2.0},
            ]
            states = compute_segment_states(tl, 0.0, 0.0, 0.0)
            before = evaluate_actor_timeline_v25(p, states, 0.25, "neutral", "X", False, 0.0)
            after = evaluate_actor_timeline_v25(p, states, 1.49, "neutral", "X", False, 0.0)
            # Check foot direction rotated consistently around Z by ~ang
            fd0 = np.array(before["foot_dirs"][0][:2], dtype=float)
            fd1 = np.array(after["foot_dirs"][0][:2], dtype=float)
            dot = float(np.dot(fd0 / np.linalg.norm(fd0), fd1 / np.linalg.norm(fd1)))
            self.assertAlmostEqual(dot, math.cos(ang), delta=0.18, msg=f"foot_dir did not rotate by {math.degrees(ang):.0f} deg")
            # Check foot continuity across turn -> idle boundary
            idle_after = evaluate_actor_timeline_v25(p, states, 1.51, "neutral", "X", False, 0.0)
            fd2 = np.array(idle_after["foot_dirs"][0][:2], dtype=float)
            self.assertGreater(float(np.dot(fd1 / np.linalg.norm(fd1), fd2 / np.linalg.norm(fd2))), 0.90)

    def test_bone_lengths_invariant_across_pose_blend(self):
        p = get_profile("max")
        bl = profile_bone_lengths(p)
        tl = [
            {"action": "walk", "start": 0.0, "end": 2.0, "walk_range": [-1.0, 0.8]},
            {"action": "punch", "start": 2.0, "end": 4.0},
        ]
        states = compute_segment_states(tl, -1.0, 0.0, 0.0)
        pa = evaluate_actor_timeline_v25(p, states, 1.90, "determination", "X", False, 0.0)
        pb = evaluate_actor_timeline_v25(p, states, 2.30, "determination", "X", False, 0.0)
        for alpha in (0.1, 0.25, 0.5, 0.75, 0.9):
            pm = blend_poses_v25(pa, pb, alpha, profile=p)
            for arm in pm["arms"]:
                l_u = float(np.linalg.norm(arm[1] - arm[0]))
                l_f = float(np.linalg.norm(arm[2] - arm[1]))
                self.assertAlmostEqual(l_u, bl["upper_arm"], delta=1e-3)
                self.assertAlmostEqual(l_f, bl["forearm"], delta=1e-3)
            for leg in pm["legs"]:
                l_t = float(np.linalg.norm(leg[1] - leg[0]))
                l_s = float(np.linalg.norm(leg[2] - leg[1]))
                self.assertAlmostEqual(l_t, bl["thigh"], delta=1e-3)
                self.assertAlmostEqual(l_s, bl["shin"], delta=1e-3)

    def test_forward_backward_sideways_locomotion(self):
        for act, exp_axis, exp_sign in (
            ("walk", 0, 1),
            ("walk_back", 0, -1),
            ("strafe_left", 1, 1),
            ("strafe_right", 1, -1),
        ):
            tl = [{"action": act, "start": 0.0, "end": 2.0}]
            states = compute_segment_states(tl, 0.0, 0.0, 0.0)
            p = get_profile("max")
            pose = evaluate_actor_timeline_v25(p, states, 1.9, "neutral", "X", False, 0.0)
            val = float(pose["root"][exp_axis])
            self.assertGreater(val * exp_sign, 0.3, f"{act} failed expected axis {exp_axis} sign {exp_sign}: root={pose['root']}")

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
        self.assertLess(hand_jump, 0.12)

    def test_defect4_shot_timeline_strictly_valid(self):
        bad_shots = [
            {"start": 5.0, "end": 2.0, "type": "wide_est"},
            {"start": -1.0, "end": 3.0, "type": "low_hero"},
            {"start": 3.0, "end": 3.0, "type": "medium_3q"},
            {"start": 7.0, "end": 12.0, "type": "closeup_speaker"},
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
        k_prev = cache_key_v25(sc, "preview", "blender", {"samples": 8})
        self.assertNotEqual(k_vtk, k_bl)
        self.assertNotEqual(k_bl, k_bl2)
        self.assertNotEqual(k_bl, k_prev)
        with mock.patch("v25_engine._renderer_source_hashes", return_value={"v25_motion.py": "deadbeef"}):
            k_src = cache_key_v25(sc, "draft", "blender", {"samples": 8})
        self.assertNotEqual(k_bl, k_src)
        with mock.patch("v25_engine._voice_model_fingerprints", return_value={"voices/kokoro-v1.0.onnx": "123:456"}):
            k_vm = cache_key_v25(sc, "draft", "blender", {"samples": 8})
        self.assertNotEqual(k_bl, k_vm)

    def test_defect7_blender_skeletal_armature_and_error_on_bad_asset(self):
        blender = find_blender()
        self.assertIsNotNone(blender, "Blender 4.x must be installed for V25 backend")
        worker_path = Path(__file__).resolve().parent.parent / "v25_blender_worker.py"
        prof = get_profile("max")
        rest_states = compute_segment_states([{"action": "idle_calm", "start": 0.0, "end": 1.0}], 0.0, 0.0, 0.0)
        raw_rest = evaluate_actor_timeline_v25(prof, rest_states, 0.0, "neutral", "X", False, 0.0)
        from v25_engine import _serialize_pose
        rest_json = json.dumps(_serialize_pose(raw_rest))
        prof_json = json.dumps(prof.to_dict())
        py_expr = (
            f"import sys, json; sys.path.insert(0, '{worker_path.parent}'); "
            "import bpy, v25_blender_worker as w; "
            "bpy.ops.wm.read_factory_settings(use_empty=True); "
            f"pdict = json.loads({prof_json!r}); "
            f"rpose = json.loads({rest_json!r}); "
            "rig = w._create_rigged_character_blender(pdict, rpose, 0); "
            "arm = rig['armature']; "
            "assert arm.type == 'ARMATURE' and len(arm.data.bones) == 18, len(arm.data.bones); "
            "skinned = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]; "
            "assert len(skinned) >= 5, len(skinned); "
            "bad_ok = False\n"
            "try:\n"
            "  w._import_and_retarget_glb_character('/nonexistent/bad.xyz', pdict)\n"
            "except (FileNotFoundError, ValueError, RuntimeError):\n"
            "  bad_ok = True\n"
            "assert bad_ok, 'Expected error for unsupported/missing asset'\n"
            "print('BLENDER_RIG_TEST_OK', len(arm.data.bones), len(skinned))"
        )
        res = subprocess.run([blender, "--background", "--python-exit-code", "1", "--python-expr", py_expr], capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, msg=f"Blender failed:\n{res.stdout}\n{res.stderr}")
        self.assertIn("BLENDER_RIG_TEST_OK 18", res.stdout)


if __name__ == "__main__":
    unittest.main()
