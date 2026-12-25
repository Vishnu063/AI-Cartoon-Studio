"""Automated regression tests for AI Cartoon Studio V26 (layering, secondary motion, subframe continuity, evaluated Blender rig, camera, cache)."""
import json
import math
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from v23_profiles import get_profile, profile_bone_lengths
from v25_engine import _serialize_pose, find_blender
from v25_motion import compute_segment_states
from v26_engine import cache_key_v26
from v26_motion import apply_secondary_motion_v26, evaluate_actor_timeline_v26, measure_temporal_smoothness


class V26RegressionTests(unittest.TestCase):
    def test_secondary_motion_preserves_bone_lengths_and_feet(self):
        p = get_profile("max")
        bl = profile_bone_lengths(p)
        st = compute_segment_states([{"action": "walk", "start": 0.0, "end": 2.0}], 0.0, 0.0, 0.0)
        for fi in range(30):
            t = fi / 30.0
            base = evaluate_actor_timeline_v26(p, st, t, "neutral", "X", False, 0.0, enable_secondary=False)
            sec = apply_secondary_motion_v26(base, p, t)
            for arm in sec["arms"]:
                self.assertAlmostEqual(float(np.linalg.norm(arm[1] - arm[0])), bl["upper_arm"], delta=1e-3)
                self.assertAlmostEqual(float(np.linalg.norm(arm[2] - arm[1])), bl["forearm"], delta=1e-3)
            # Feet untouched by upper-body breathing!
            for i in range(2):
                np.testing.assert_allclose(sec["legs"][i][2], base["legs"][i][2], atol=1e-6)

    def test_upper_lower_body_layering_keeps_feet_locked(self):
        p = get_profile("max")
        low = compute_segment_states([{"action": "walk", "start": 0.0, "end": 2.0}], 0.0, 0.0, 0.0)
        up = compute_segment_states([{"action": "talk", "start": 0.0, "end": 2.0}], 0.0, 0.0, 0.0)
        poses = [evaluate_actor_timeline_v26(p, low, fi / 30.0, "happiness", "C", True, 0.0, upper_states=up, upper_weight=0.85) for fi in range(60)]
        metrics = measure_temporal_smoothness(poses, 30.0, p)
        self.assertLess(metrics["max_bone_err_mm"], 1.0)
        self.assertLess(metrics["max_stance_slide_cm"], 0.20)

    def test_subframe_continuity_and_smooth_curves(self):
        p = get_profile("max")
        tl = [
            {"action": "walk", "start": 0.0, "end": 1.2},
            {"action": "run", "start": 1.2, "end": 2.4},
            {"action": "turn_around", "start": 2.4, "end": 3.2, "angle": math.pi / 2.0},
            {"action": "idle_calm", "start": 3.2, "end": 4.0},
        ]
        st = compute_segment_states(tl, 0.0, 0.0, 0.0)
        poses = [evaluate_actor_timeline_v26(p, st, fi / 120.0, "determination", "X", False, 0.0) for fi in range(4 * 120)]
        metrics = measure_temporal_smoothness(poses, 120.0, p)
        self.assertLess(metrics["max_bone_err_mm"], 1.0)
        self.assertLess(metrics["max_speed_mps"], 3.5)

    def test_v26_cache_key_sensitive_to_source_and_dof(self):
        sc = {"id": "s26", "environment": "rooftop"}
        k1 = cache_key_v26(sc, "draft", "blender", {"samples": 4, "use_dof": True})
        k2 = cache_key_v26(sc, "draft", "blender", {"samples": 4, "use_dof": False})
        self.assertNotEqual(k1, k2)
        with mock.patch("v26_engine._source_hashes_v26", return_value={"v26_motion.py": "cafebabe"}):
            self.assertNotEqual(k1, cache_key_v26(sc, "draft", "blender", {"samples": 4, "use_dof": True}))

    def test_v26_blender_rig_accuracy_and_camera_modes(self):
        blender = find_blender()
        self.assertIsNotNone(blender)
        worker_dir = Path(__file__).resolve().parent.parent
        p = get_profile("max")
        tl = [
            {"action": "walk", "start": 0.0, "end": 1.0},
            {"action": "turn_around", "start": 1.0, "end": 1.8, "angle": math.pi / 2.0},
            {"action": "kick", "start": 1.8, "end": 2.6},
        ]
        st = compute_segment_states(tl, -0.8, 0.0, 0.0)
        poses = [_serialize_pose(evaluate_actor_timeline_v26(p, st, fi / 10.0, "determination", "X", False, 0.0)) for fi in range(27)]
        with tempfile.TemporaryDirectory() as td:
            jp = Path(td) / "v26_eval.json"
            jp.write_text(json.dumps({"profile": p.to_dict(), "poses": poses}))
            py = f"""
import sys, json, bpy
sys.path.insert(0, '{worker_dir}')
import v26_blender_worker as w26
import v25_blender_worker as w25
from mathutils import Vector

d = json.loads(open('{jp}').read())
bpy.ops.wm.read_factory_settings(use_empty=True)
rig = w26._create_rigged_character_v26(d['profile'], d['poses'][0], 0)
arm = rig['armature']
assert len(arm.data.bones) == 18
max_h = 0.0; max_f = 0.0
for fi, pose in enumerate(d['poses']):
    w25._keyframe_armature_pose(rig, pose, fi + 1)
    bpy.context.scene.frame_set(fi + 1)
    bpy.context.view_layer.update()
    mw = arm.matrix_world
    for bn, tgt in (('Hand_R', pose['arms'][0][2]), ('Hand_L', pose['arms'][1][2])):
        max_h = max(max_h, (mw @ arm.pose.bones[bn].head - Vector(tgt)).length * 100.0)
    for bn, tgt in (('Foot_R', pose['legs'][0][2]), ('Foot_L', pose['legs'][1][2])):
        max_f = max(max_f, (mw @ arm.pose.bones[bn].head - Vector(tgt)).length * 100.0)
assert max_h < 0.5, f'V26 hand err {{max_h:.3f}}cm'
assert max_f < 0.5, f'V26 foot err {{max_f:.3f}}cm'
for mode in ('dolly_in', 'orbit_slow', 'extreme_closeup', 'high_angle', 'front_closeup'):
    pos, tgt = w26.compute_camera_pose_v26(mode, [d['poses'][-1]], 0, 0, shot_u=0.5)
    assert pos.z >= 0.45 and (pos - tgt).length > 0.5
print(f'V26_BLENDER_OK hand={{max_h:.3f}}cm foot={{max_f:.3f}}cm')
"""
            res = subprocess.run([blender, "--background", "--python-exit-code", "1", "--python-expr", py], capture_output=True, text=True, timeout=90)
            self.assertEqual(res.returncode, 0, msg=f"V26 Blender failed:\n{res.stdout}\n{res.stderr}")
            self.assertIn("V26_BLENDER_OK", res.stdout)


if __name__ == "__main__":
    unittest.main()
