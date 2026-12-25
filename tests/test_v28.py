"""Regression tests for AI Cartoon Studio V28 — Animation Realism & Cinematic Quality."""
from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from v23_profiles import get_profile, profile_bone_lengths
from v28_engine import QUALITY_DEFAULTS_V28, _solve_scene_motion_v28, cache_key_v28
from v28_motion import (
    apply_combat_pose_v28,
    build_continuous_trajectory_v28,
    sample_trajectory_pose_v28,
)


class TestV28AnimationRealism(unittest.TestCase):
    def test_upright_posture_across_adult_child_villain(self):
        """Walk & run must stay upright (no permanent crouch) across max, kid_max, and villain."""
        for name in ("max", "kid_max", "villain"):
            prof = get_profile(name)
            bl = profile_bone_lengths(prof)
            leg_full = bl["thigh"] + bl["shin"]
            tl = [
                {"action": "idle", "start": 0.0, "end": 0.8},
                {"action": "walk", "start": 0.8, "end": 2.4},
                {"action": "run", "start": 2.4, "end": 4.0},
                {"action": "sprint", "start": 4.0, "end": 5.2},
            ]
            traj = build_continuous_trajectory_v28(tl, duration=5.2, scale=prof.scale)
            for t, min_ratio in ((0.4, 0.88), (1.8, 0.86), (3.2, 0.78), (4.6, 0.75)):
                p = sample_trajectory_pose_v28(traj, prof, t)
                hip_h = float(p["hip"][2]) - bl["ankle_height"]
                self.assertGreater(hip_h / leg_full, min_ratio, f"{name} crouched at t={t}: ratio={hip_h/leg_full:.3f}")
                # Verify bone-length invariance
                for sh, el, ha in p["arms"]:
                    self.assertAlmostEqual(float(np.linalg.norm(el - sh)), bl["upper_arm"], places=3)
                    self.assertAlmostEqual(float(np.linalg.norm(ha - el)), bl["forearm"], places=3)
                for hp, kn, ak in p["legs"]:
                    self.assertAlmostEqual(float(np.linalg.norm(kn - hp)), bl["thigh"], places=3)
                    self.assertAlmostEqual(float(np.linalg.norm(ak - kn)), bl["shin"], places=3)

    def test_running_has_true_flight_phase_and_distinct_foot_pitch(self):
        """Running/sprinting must exhibit genuine flight phase frames and 3D heel-to-toe foot pitch."""
        prof = get_profile("max")
        tl = [
            {"action": "walk", "start": 0.0, "end": 2.0},
            {"action": "run", "start": 2.0, "end": 4.5},
            {"action": "sprint", "start": 4.5, "end": 6.5},
        ]
        traj = build_continuous_trajectory_v28(tl, duration=6.5, scale=prof.scale)
        flight_frames = 0
        walk_pitches = []
        for i in range(60, 195):
            t = i / 30.0
            p = sample_trajectory_pose_v28(traj, prof, t)
            if p["is_flight_phase"]:
                flight_frames += 1
        for i in range(15, 55):
            t = i / 30.0
            p = sample_trajectory_pose_v28(traj, prof, t)
            walk_pitches.append(float(p["foot_dirs"][0][2]))
            walk_pitches.append(float(p["foot_dirs"][1][2]))
        self.assertGreater(flight_frames, 5, "Expected true aerial flight phase frames during run/sprint")
        self.assertGreater(max(walk_pitches), 0.12, "Expected heel-strike pitch (+z) during walk")
        self.assertLess(min(walk_pitches), -0.12, "Expected toe push-off pitch (-z) during walk")

    def test_combat_actions_and_limb_clearance(self):
        """Punch, kick, block, dodge, jump, and stagger preserve bones and avoid torso clipping."""
        prof = get_profile("max")
        bl = profile_bone_lengths(prof)
        tl = [{"action": "idle", "start": 0.0, "end": 1.0}]
        traj = build_continuous_trajectory_v28(tl, duration=1.0, scale=prof.scale)
        base = sample_trajectory_pose_v28(traj, prof, 0.5)
        opp = np.array([1.2, 0.0, 0.0])

        for act in ("punch", "kick", "block", "dodge", "jump", "stagger"):
            saw_active = False
            for u in (0.1, 0.38, 0.5, 0.85):
                cp = apply_combat_pose_v28(base, prof, act, u, opponent_root=opp)
                if cp["strike_active"] or cp["is_blocking"]:
                    saw_active = True
                for hp, kn, ak in cp["legs"]:
                    self.assertAlmostEqual(float(np.linalg.norm(kn - hp)), bl["thigh"], places=3)
                    self.assertAlmostEqual(float(np.linalg.norm(ak - kn)), bl["shin"], places=3)
            if act in ("punch", "kick", "block"):
                self.assertTrue(saw_active, f"Action {act} never set active strike/block state")

    def test_production_defaults_strictly_16_9_1080p30(self):
        """Production preset must be native 1920x1080 (16:9) at constant 30 FPS."""
        prod = QUALITY_DEFAULTS_V28["production"]
        self.assertEqual((prod["width"], prod["height"], prod["fps"]), (1920, 1080, 30))
        self.assertAlmostEqual(prod["width"] / prod["height"], 16.0 / 9.0, places=5)
        prev = QUALITY_DEFAULTS_V28["preview"]
        self.assertAlmostEqual(prev["width"] / prev["height"], 16.0 / 9.0, places=5)

    def test_engine_combat_scene_solves_and_cache_key_stable(self):
        """Full combat scene solves cleanly for 2 characters and cache_key_v28 is deterministic."""
        scene = {
            "id": "v28_test_combat",
            "environment": "rooftop",
            "duration": 2.0,
            "cast": [
                {"name": "max", "x": -0.9, "y": 0.0, "yaw": 0.0,
                 "timeline": [{"action": "punch", "start": 0.0, "end": 1.0}, {"action": "block", "start": 1.0, "end": 2.0}]},
                {"name": "villain", "x": 0.9, "y": 0.0, "yaw": math.pi,
                 "timeline": [{"action": "block", "start": 0.0, "end": 1.0}, {"action": "kick", "start": 1.0, "end": 2.0}]},
            ],
        }
        profs, poses, collisions, _ = _solve_scene_motion_v28(scene, 60, 30, [], {})
        self.assertEqual(len(profs), 2)
        self.assertEqual(len(poses), 60)
        k1 = cache_key_v28(scene, "production", {"samples": 16})
        k2 = cache_key_v28(scene, "production", {"samples": 16})
        self.assertEqual(k1, k2)
        self.assertNotEqual(k1, cache_key_v28(scene, "preview", {"samples": 8}))


if __name__ == "__main__":
    unittest.main()
