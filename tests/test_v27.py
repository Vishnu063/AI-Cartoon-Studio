"""Automated regression tests for AI Cartoon Studio V27 (natural speeds, trapezoidal velocity, gait continuity, collision-aware camera, pacing, cache)."""
import math
import unittest
from unittest import mock

import numpy as np

from v23_profiles import get_profile
from v26_motion import measure_temporal_smoothness
from v27_camera import ENV_CAMERA_BOUNDS, avoid_character_occlusion, clamp_camera_to_env, damp_camera_state
from v27_engine import cache_key_v27
from v27_motion import (
    SPEED_TABLE_V27,
    compute_segment_states_v27,
    evaluate_actor_timeline_v27,
    trapezoidal_progress,
)
from v27_pacing import compile_narration_shots_v27


class V27RegressionTests(unittest.TestCase):
    def test_realistic_locomotion_speeds(self):
        p = get_profile("max")
        self.assertTrue(1.2 <= SPEED_TABLE_V27["walk"] <= 1.5)
        self.assertTrue(1.5 <= SPEED_TABLE_V27["fast_walk"] <= 1.9)
        self.assertTrue(2.5 <= SPEED_TABLE_V27["run"] <= 4.0)
        self.assertTrue(4.0 <= SPEED_TABLE_V27["sprint"] <= 6.0)
        for act, lo, hi in (("walk", 1.2, 1.5), ("fast_walk", 1.5, 1.9), ("run", 2.5, 4.0), ("sprint", 4.0, 6.0)):
            st = compute_segment_states_v27([{"action": act, "start": 0.0, "end": 2.0}], 0.0, 0.0, 0.0, scale=p.scale)
            dist = math.hypot(st[0]["x1"] - st[0]["x0"], st[0]["y1"] - st[0]["y0"])
            avg_spd = dist / 2.0
            self.assertTrue(lo <= avg_spd <= hi, f"{act} avg_spd={avg_spd:.2f} outside [{lo},{hi}]")

    def test_trapezoidal_velocity_has_steady_cruise(self):
        # At 25%, 50%, 75% of a 3s walk, normalized speed should be steady cruise (equal!)
        _, v25 = trapezoidal_progress(0.75, 3.0, accel_in=True, decel_out=True)
        _, v50 = trapezoidal_progress(1.50, 3.0, accel_in=True, decel_out=True)
        _, v75 = trapezoidal_progress(2.25, 3.0, accel_in=True, decel_out=True)
        self.assertAlmostEqual(v25, v50, places=4)
        self.assertAlmostEqual(v50, v75, places=4)

    def test_momentum_and_gait_phase_continuity_walk_to_run(self):
        p = get_profile("max")
        tl = [
            {"action": "walk", "start": 0.0, "end": 1.5},
            {"action": "run", "start": 1.5, "end": 3.0},
        ]
        st = compute_segment_states_v27(tl, 0.0, 0.0, 0.0, scale=p.scale)
        # Walk does NOT brake to zero before run; run does NOT start from zero!
        self.assertFalse(st[0]["decel_out"])
        self.assertFalse(st[1]["accel_in"])
        self.assertAlmostEqual(st[1]["phase0"], st[0]["phase1"], places=6)
        self.assertGreater(st[1]["phase1"], st[0]["phase1"])

        poses = [evaluate_actor_timeline_v27(p, st, fi / 120.0, "determination", "X", False, 0.0) for fi in range(3 * 120)]
        m = measure_temporal_smoothness(poses, 120.0, p)
        self.assertLess(m["max_bone_err_mm"], 1.0)

    def test_planted_foot_slide_under_0_2cm_v27(self):
        p = get_profile("max")
        for act in ("walk", "fast_walk", "run", "walk_back", "strafe_left"):
            st = compute_segment_states_v27([{"action": act, "start": 0.0, "end": 2.0}], 0.0, 0.0, 0.0, scale=p.scale)
            poses = [evaluate_actor_timeline_v27(p, st, fi / 30.0, "neutral", "X", False, 0.0) for fi in range(60)]
            m = measure_temporal_smoothness(poses, 30.0, p)
            self.assertLess(m["max_stance_slide_cm"], 0.20, f"{act} stance slide {m['max_stance_slide_cm']:.3f} cm/f")
            self.assertLess(m["max_bone_err_mm"], 1.0)

    def test_fps_independent_camera_damping_and_hard_cut(self):
        def sim(fps):
            pos, tgt = (0.0, -5.0, 1.5), (0.0, 0.0, 1.2)
            for _ in range(fps):
                pos, tgt = damp_camera_state(pos, tgt, (2.0, -3.0, 1.8), (1.0, 0.0, 1.2), 1.0 / fps, False, tau_pos=0.25)
            return pos

        p24, p30, p120 = sim(24), sim(30), sim(120)
        for i in range(3):
            self.assertAlmostEqual(p24[i], p30[i], delta=0.02)
            self.assertAlmostEqual(p30[i], p120[i], delta=0.02)

        # Hard cut MUST jump instantly with zero bleed!
        cp, ct = damp_camera_state((0.0, -5.0, 1.5), (0.0, 0.0, 1.2), (4.0, -2.0, 2.0), (1.0, 1.0, 1.2), 1 / 30.0, is_hard_cut=True)
        self.assertEqual(cp, (4.0, -2.0, 2.0))
        self.assertEqual(ct, (1.0, 1.0, 1.2))

    def test_camera_wall_bounds_and_head_occlusion_avoidance(self):
        for env, (xmin, xmax, ymin, ymax, zmin, zmax) in ENV_CAMERA_BOUNDS.items():
            out = clamp_camera_to_env((99.0, 99.0, -2.0), env)
            self.assertEqual(out, (xmax, ymax, zmin))

        # Place Villain's head directly on the line-of-sight from camera to Max -> solver must push camera away!
        cp = [
            {"head": [0.0, 0.0, 1.6]},   # target Max
            {"head": [0.0, -1.5, 1.6]},  # occluder Villain
        ]
        cam_safe = avoid_character_occlusion((0.0, -3.2, 1.6), (0.0, 0.0, 1.6), cp, target_idx=0, env_name="rooftop")
        self.assertNotAlmostEqual(cam_safe[0], 0.0, delta=0.20)

    def test_narration_pacing_compiler_density_and_validity(self):
        dialogue = [
            {"speaker": "max", "start": 0.4, "actual_duration": 2.4},
            {"speaker": "villain", "start": 4.2, "actual_duration": 1.8},
            {"speaker": "max", "start": 8.0, "actual_duration": 2.6},
            {"speaker": "villain", "start": 14.0, "actual_duration": 2.0},
            {"speaker": "max", "start": 20.0, "actual_duration": 3.0},
            {"speaker": "max", "start": 28.0, "actual_duration": 2.8},
            {"speaker": "villain", "start": 35.0, "actual_duration": 2.2},
        ]
        shots = compile_narration_shots_v27(40.4, dialogue, ["max", "villain"], [{"time": 18.5}, {"time": 31.2}])
        self.assertEqual(shots[0]["start"], 0.0)
        self.assertEqual(shots[-1]["end"], 40.4)
        self.assertGreaterEqual(len(shots), 24)
        for i, sh in enumerate(shots):
            self.assertLess(sh["start"], sh["end"])
            if i > 0:
                self.assertAlmostEqual(sh["start"], shots[i - 1]["end"], places=3)
                self.assertNotEqual(sh["type"], shots[i - 1]["type"])

    def test_v27_cache_key_invalidation(self):
        sc = {"id": "s27", "environment": "rooftop"}
        k1 = cache_key_v27(sc, "draft", {"samples": 3})
        k2 = cache_key_v27(sc, "production", {"samples": 3})
        self.assertNotEqual(k1, k2)
        with mock.patch("v27_engine._source_hashes_v27", return_value={"v27_motion.py": "deadbeef"}):
            self.assertNotEqual(k1, cache_key_v27(sc, "draft", {"samples": 3}))

    def test_planted_turn_foot_stability_v27(self):
        """During 90-degree turn_around, grounded supporting foot must stay planted (< 0.2 cm/frame slide)."""
        p = get_profile("max")
        st = compute_segment_states_v27([{"action": "turn_around", "start": 0.0, "end": 1.0, "angle": math.pi / 2.0}], 0.0, 0.0, 0.0, scale=p.scale)
        poses = [evaluate_actor_timeline_v27(p, st, fi / 30.0, "neutral", "X", False, 0.0) for fi in range(31)]
        m = measure_temporal_smoothness(poses, 30.0, p)
        self.assertLess(m["max_stance_slide_cm"], 0.20, f"Planted turn foot slid {m['max_stance_slide_cm']:.3f} cm/f")
        self.assertLess(m["max_bone_err_mm"], 1.0)

    def test_blender_bvh_camera_collision_and_dof(self):
        """Verify real Blender BVHTree raycast stops camera from sitting behind rooftop parapet/wall."""
        import subprocess
        from pathlib import Path
        from v25_engine import find_blender

        blender = find_blender()
        self.assertIsNotNone(blender)
        worker_dir = Path(__file__).resolve().parent.parent
        py = f"""
import sys, bpy
sys.path.insert(0, '{worker_dir}')
import v25_blender_worker as w25
import v26_blender_worker as w26
from mathutils import Vector

w25._clear_scene()
w26._build_environment_v26('school', 'warm')
tree = w25.build_environment_collision_tree()
assert tree is not None
# Attempt to place camera BEHIND the school BackWall (y = 3.2) looking at Max at (0, 0, 1.4)
tgt = Vector((0.0, 0.0, 1.4))
blocked_pos = Vector((0.0, 5.2, 1.4))
safe_pos, lens_scale = w25.avoid_camera_obstruction(blocked_pos, tgt, tree, clearance=0.20)
assert safe_pos.y < 3.05 or safe_pos.y < 0.0, f'Camera stayed behind BackWall: {{safe_pos}}'
assert 0.2 <= lens_scale <= 1.05
print('V27_BVH_OK', round(safe_pos.y, 3), round(lens_scale, 3))
"""
        res = subprocess.run([blender, "--background", "--python-exit-code", "1", "--python-expr", py], capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, msg=f"BVH test failed:\n{res.stdout}\n{res.stderr}")
        self.assertIn("V27_BVH_OK", res.stdout)

    def test_continuous_trajectory_accel_and_zero_slide(self):
        """Timeline-wide 120 Hz trajectory must hold peak accel <= 4.5 m/s^2 & slide < 0.05 cm/f."""
        from v27_trajectory import build_continuous_trajectory_v27, sample_trajectory_pose_v27

        p = get_profile("max")
        tl = [
            {"action": "idle_calm", "start": 0.0, "end": 0.8},
            {"action": "walk", "start": 0.8, "end": 2.4},
            {"action": "run", "start": 2.4, "end": 4.0},
            {"action": "walk", "start": 4.0, "end": 5.6},
            {"action": "idle_calm", "start": 5.6, "end": 7.0},
        ]
        traj = build_continuous_trajectory_v27(tl, 7.0, 0.0, 0.0, 0.0, p.scale, max_accel=4.2)
        poses = [sample_trajectory_pose_v27(traj, p, fi / 30.0) for fi in range(7 * 30)]
        m = measure_temporal_smoothness(poses, 30.0, p)
        self.assertLessEqual(traj["max_accel_measured"], 4.5)
        self.assertLess(m["max_accel_mps2"], 4.5)
        self.assertLess(m["max_stance_slide_cm"], 0.05)
        self.assertLess(m["max_bone_err_mm"], 0.5)

    def test_production_engine_uses_continuous_trajectory(self):
        """Prove v27_engine._solve_scene_motion_v27 actually uses v27_trajectory (accel <= 4.5, slide < 0.05)."""
        from v27_engine import _solve_scene_motion_v27

        scene = {
            "cast": [{
                "name": "max", "x": 0.0, "y": 0.0, "yaw": 0.0,
                "timeline": [
                    {"action": "idle_calm", "start": 0.0, "end": 0.8},
                    {"action": "walk", "start": 0.8, "end": 2.4},
                    {"action": "run", "start": 2.4, "end": 4.0},
                    {"action": "walk", "start": 4.0, "end": 5.6},
                    {"action": "idle_calm", "start": 5.6, "end": 7.0},
                ],
            }],
        }
        profiles, poses_all, _, _ = _solve_scene_motion_v27(scene, 7 * 30, 30, [], {})
        m = measure_temporal_smoothness([cp[0] for cp in poses_all], 30.0, profiles[0])
        self.assertLess(m["max_accel_mps2"], 4.5, f"Production engine accel spike: {m['max_accel_mps2']}")
        self.assertLess(m["max_stance_slide_cm"], 0.05, f"Production engine slide: {m['max_stance_slide_cm']}")
        self.assertLess(m["max_bone_err_mm"], 0.5)

    def test_production_mixed_actions_keep_continuous_root(self):
        """Specialized action transitions cannot reset the integrated root."""
        from v27_engine import _solve_scene_motion_v27
        for actions in (
            ("walk", "run", "talk", "walk", "idle"),
            ("walk", "turn_around", "walk", "idle"),
            ("walk", "punch", "idle"),
            ("walk", "kick", "idle"),
            ("walk", "jump", "idle"),
        ):
            with self.subTest(actions=actions):
                tl = [{"action": a, "start": i * 1.4, "end": (i + 1) * 1.4}
                      for i, a in enumerate(actions)]
                scene = {"cast": [{"name": "max", "timeline": tl}]}
                profiles, poses, _, _ = _solve_scene_motion_v27(scene, 42 * len(actions), 30, [], {})
                m = measure_temporal_smoothness([p[0] for p in poses], 30, profiles[0])
                self.assertLessEqual(m["max_speed_mps"], 3.2)
                self.assertLessEqual(m["max_accel_mps2"], 4.5)
                self.assertLess(m["max_bone_err_mm"], 0.5)
                if "talk" in actions or "punch" in actions:
                    self.assertLess(m["max_stance_slide_cm"], 0.05)

    def test_recovery_rejects_wrong_dimensions_and_format(self):
        import tempfile
        from pathlib import Path
        from PIL import Image
        from v27_engine import detect_frame_recovery_status
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            Image.new("RGB", (64, 36)).save(d / "frame_0001.png")
            Image.new("RGB", (32, 18)).save(d / "frame_0002.png")
            Image.new("RGB", (64, 36)).save(d / "frame_0003.png", format="JPEG")
            self.assertEqual(detect_frame_recovery_status(d, 3, (64, 36)), ([1], [2, 3]))

    def test_production_gait_does_not_kneel_or_take_tiny_steps(self):
        """Real root speed alone is not enough: knees must clear the floor."""
        from v27_engine import _solve_scene_motion_v27
        from v27_trajectory import _step_len_from_speed
        tl = [
            {"action": "idle_calm", "start": 0, "end": 0.4},
            {"action": "walk", "start": 0.4, "end": 1.65},
            {"action": "run", "start": 1.65, "end": 3},
            {"action": "walk", "start": 3, "end": 4},
            {"action": "idle_calm", "start": 4, "end": 5},
        ]
        for name in ("max", "kid_max", "villain"):
            with self.subTest(name=name):
                profiles, poses, _, _ = _solve_scene_motion_v27(
                    {"cast": [{"name": name, "timeline": tl}]}, 150, 30, [], {})
                scale = profiles[0].scale
                self.assertGreater(min(p[0]["hip"][2] for p in poses), 0.70 * scale)
                self.assertGreater(min(leg[1][2] for p in poses for leg in p[0]["legs"]), 0.30 * scale)
        self.assertTrue(1.5 <= 1.35 / _step_len_from_speed(1.35, 1.0) <= 2.6)
        self.assertTrue(2.5 <= 3.1 / _step_len_from_speed(3.1, 1.0) <= 4.2)

    def test_quality_defaults_consistent(self):
        from v27_engine import QUALITY_DEFAULTS_V27

        self.assertEqual((QUALITY_DEFAULTS_V27["draft"]["width"], QUALITY_DEFAULTS_V27["draft"]["height"], QUALITY_DEFAULTS_V27["draft"]["fps"], QUALITY_DEFAULTS_V27["draft"]["samples"]), (640, 360, 24, 4))
        self.assertEqual((QUALITY_DEFAULTS_V27["preview"]["width"], QUALITY_DEFAULTS_V27["preview"]["height"], QUALITY_DEFAULTS_V27["preview"]["fps"], QUALITY_DEFAULTS_V27["preview"]["samples"]), (1280, 720, 30, 12))
        self.assertEqual((QUALITY_DEFAULTS_V27["production"]["width"], QUALITY_DEFAULTS_V27["production"]["height"], QUALITY_DEFAULTS_V27["production"]["fps"], QUALITY_DEFAULTS_V27["production"]["samples"]), (1920, 1080, 30, 16))

    def test_frame_level_recovery_detects_missing_and_corrupt(self):
        import tempfile
        from pathlib import Path
        from PIL import Image
        from v27_engine import detect_frame_recovery_status

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for bf in (1, 4):
                Image.new("RGB", (64, 36), (120, 140, 180)).save(d / f"frame_{bf:04d}.png")
            # Frame 1 & 4 valid (force > 1KB by using noise)
            arr = np.random.randint(0, 255, (64, 64, 3), dtype=np.uint8)
            for bf in (1, 4):
                Image.fromarray(arr).save(d / f"frame_{bf:04d}.png")
            # Frame 2 corrupted, frame 3 missing
            (d / "frame_0002.png").write_bytes(b"NOT_A_PNG_CORRUPT")
            valid, missing = detect_frame_recovery_status(d, 4)
            self.assertEqual(valid, [1, 4])
            self.assertEqual(missing, [2, 3])

    def test_v27_cache_invalidates_on_trajectory_source_change(self):
        sc = {"id": "s27", "environment": "rooftop"}
        k1 = cache_key_v27(sc, "production", {"samples": 16})
        with mock.patch("v27_engine._source_hashes_v27", return_value={"v27_trajectory.py": "12345678"}):
            self.assertNotEqual(k1, cache_key_v27(sc, "production", {"samples": 16}))


if __name__ == "__main__":
    unittest.main()
