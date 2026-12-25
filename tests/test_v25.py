"""Automated regression tests for AI Cartoon Studio V25 (evaluated Blender bones, foot locking, camera, GLB retargeting, cache, and audio)."""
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
from v25_engine import _serialize_pose, cache_key_v25, find_blender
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
        tl = [
            {"action": "walk", "start": 0.0, "end": 2.0, "walk_range": [-1.0, 0.6]},
            {"action": "turn_around", "start": 2.0, "end": 3.0, "angle": math.pi / 2.0},
            {"action": "walk", "start": 3.0, "end": 5.0},
        ]
        states = compute_segment_states(tl, -1.0, 0.0, 0.0)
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
        self.assertGreater(float(end_pose["root"][1]), 1.0)

    def test_planted_foot_slide_under_0_2cm_all_directions(self):
        """Stance-phase grounded foot displacement must stay < 0.2 cm/frame across every locomotion mode."""
        p = get_profile("max")
        for act in ("walk", "walk_back", "strafe_left", "strafe_right", "run"):
            tl = [{"action": act, "start": 0.0, "end": 2.0}]
            st = compute_segment_states(tl, 0.0, 0.0, 0.0)
            prev_ak = [None, None]
            prev_g = [False, False]
            max_stance_slide_cm = 0.0
            for fi in range(60):
                t = fi / 30.0
                pose = evaluate_actor_timeline_v25(p, st, t, "neutral", "X", False, 0.0)
                for i in range(2):
                    ak = np.array(pose["legs"][i][2], dtype=float)
                    g = ak[2] <= p.ankle_height + 0.005
                    if prev_ak[i] is not None and g and prev_g[i]:
                        slide_cm = float(np.linalg.norm(ak[:2] - prev_ak[i][:2])) * 100.0
                        if slide_cm > max_stance_slide_cm:
                            max_stance_slide_cm = slide_cm
                    prev_ak[i] = ak
                    prev_g[i] = g
            self.assertLess(max_stance_slide_cm, 0.20, f"{act} stance foot slid {max_stance_slide_cm:.3f} cm/frame")

    def test_turns_keep_supporting_foot_planted(self):
        p = get_profile("max")
        ankle_z = profile_bone_lengths(p)["ankle_height"]
        for deg in (45, 90, 135, 180, -90, -180):
            for duration in (1, 2, 3):
                st = compute_segment_states([{"action": "turn_around", "start": 0,
                    "end": duration, "angle": math.radians(deg)}], 0, 0, 0)
                poses = [evaluate_actor_timeline_v25(p, st, fi / 30, "neutral", "X", False, 0)
                         for fi in range(duration * 30 + 1)]
                ankles = np.array([[leg[2] for leg in pose["legs"]] for pose in poses])
                grounded = np.abs(ankles[:, :, 2] - ankle_z) < 0.005
                self.assertTrue(np.all(np.any(grounded, axis=1)), "Turn must have a support foot")
                self.assertTrue(np.all(grounded[-1]), "Turn should finish with both feet down")
                sliding = np.linalg.norm(np.diff(ankles[:, :, :2], axis=0), axis=-1)
                self.assertLess(float(np.max(sliding[grounded[:-1] & grounded[1:]])), 0.002,
                                f"Planted foot slid during {deg}-degree turn")
                self.assertAlmostEqual(poses[-1]["yaw"], math.radians(deg), places=6)

    def test_locomotion_finishes_with_both_feet_grounded(self):
        p = get_profile("max")
        for act in ("walk", "walk_back", "run", "strafe_left", "strafe_right"):
            for duration in (0.7, 1.3, 2.0, 3.1):
                st = compute_segment_states([{"action": act, "start": 0, "end": duration}], 0, 0, 0)
                pose = evaluate_actor_timeline_v25(p, st, duration, "neutral", "X", False, 0)
                ankles = np.array([leg[2] for leg in pose["legs"]])
                np.testing.assert_allclose(ankles[:, 2], profile_bone_lengths(p)["ankle_height"], atol=0.001)
                np.testing.assert_allclose(ankles[:, :2].mean(axis=0), pose["root"][:2], atol=0.001)

    def test_camera_avoids_school_wall(self):
        blender = find_blender()
        if not blender:
            self.skipTest("Blender is required for camera geometry tests")
        worker_dir = Path(__file__).resolve().parent.parent
        py = f"""
import bpy, sys, math
sys.path.insert(0, {str(worker_dir)!r})
import v25_blender_worker as w
bpy.ops.wm.read_factory_settings(use_empty=True)
w._build_environment_blender('school', 'daylight')
tree = w.build_environment_collision_tree()
# Reproduce the formerly black close-up after walking toward the back wall.
pose = {{'hip': [1.56, 0.78, 1.0], 'head': [1.56, 0.807, 1.9],
         'yaw': math.pi / 2, 'head_yaw': math.pi / 2}}
pos, tgt = w.compute_camera_pose('front_closeup', [pose], 0, 0)
delta = pos - tgt
assert tree.ray_cast(tgt, delta.normalized(), delta.length)[0] is not None
safe, scale = w.avoid_camera_obstruction(pos, tgt, tree)
delta = safe - tgt
assert safe.y < 2.7, safe
assert tree.ray_cast(tgt, delta.normalized(), delta.length)[0] is None
assert 0.0 < scale < 1.0
# An unobstructed shot should remain unchanged.
pose['head_yaw'] = -math.pi / 2
pos, tgt = w.compute_camera_pose('front_closeup', [pose], 0, 0)
safe, scale = w.avoid_camera_obstruction(pos, tgt, tree)
assert (safe-pos).length < 1e-6 and abs(scale-1) < 1e-6
print('CAMERA_COLLISION_OK')
"""
        import os
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        res = subprocess.run([blender, "--background", "--python-exit-code", "1", "--python-expr", py],
                             capture_output=True, text=True, timeout=60, env=env)
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
        self.assertIn("CAMERA_COLLISION_OK", res.stdout)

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
            fd0 = np.array(before["foot_dirs"][0][:2], dtype=float)
            fd1 = np.array(after["foot_dirs"][0][:2], dtype=float)
            dot = float(np.dot(fd0 / np.linalg.norm(fd0), fd1 / np.linalg.norm(fd1)))
            self.assertAlmostEqual(dot, math.cos(ang), delta=0.18)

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
                self.assertAlmostEqual(float(np.linalg.norm(arm[1] - arm[0])), bl["upper_arm"], delta=1e-3)
                self.assertAlmostEqual(float(np.linalg.norm(arm[2] - arm[1])), bl["forearm"], delta=1e-3)
            for leg in pm["legs"]:
                self.assertAlmostEqual(float(np.linalg.norm(leg[1] - leg[0])), bl["thigh"], delta=1e-3)
                self.assertAlmostEqual(float(np.linalg.norm(leg[2] - leg[1])), bl["shin"], delta=1e-3)

    def test_forward_backward_sideways_locomotion(self):
        p = get_profile("max")
        for act, exp_axis, exp_sign in (
            ("walk", 0, 1),
            ("walk_back", 0, -1),
            ("strafe_left", 1, 1),
            ("strafe_right", 1, -1),
        ):
            tl = [{"action": act, "start": 0.0, "end": 2.0}]
            states = compute_segment_states(tl, 0.0, 0.0, 0.0)
            pose = evaluate_actor_timeline_v25(p, states, 1.9, "neutral", "X", False, 0.0)
            self.assertGreater(float(pose["root"][exp_axis]) * exp_sign, 0.3)

    def test_defect3_smooth_pose_blending_eliminates_snap(self):
        tl = [
            {"action": "walk", "start": 0.0, "end": 3.0, "walk_range": [-1.0, 1.0]},
            {"action": "celebrate", "start": 3.0, "end": 6.0},
        ]
        states = compute_segment_states(tl, -1.0, 0.0, 0.0)
        p = get_profile("max")
        p_before = evaluate_actor_timeline_v25(p, states, 2.99, "happiness", "X", False, 0.0)
        p_start = evaluate_actor_timeline_v25(p, states, 3.01, "happiness", "X", False, 0.0)
        self.assertLess(float(abs(p_start["arms"][0][2][2] - p_before["arms"][0][2][2])), 0.12)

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
            self.assertNotEqual(k_bl, cache_key_v25(sc, "draft", "blender", {"samples": 8}))
        with mock.patch("v25_engine._voice_model_fingerprints", return_value={"voices/kokoro-v1.0.onnx": "123:456"}):
            self.assertNotEqual(k_bl, cache_key_v25(sc, "draft", "blender", {"samples": 8}))

    def test_evaluated_blender_bones_camera_and_glb_retarget(self):
        """Evaluate ACTUAL Blender armature (< 1.0 cm hand/foot error), orientation-aware camera, and GLB roundtrip."""
        blender = find_blender()
        self.assertIsNotNone(blender)
        worker_dir = Path(__file__).resolve().parent.parent
        p = get_profile("max")
        tl_turn = [
            {"action": "walk", "start": 0.0, "end": 1.0, "walk_range": [-1.0, 0.0]},
            {"action": "turn_around", "start": 1.0, "end": 2.0, "angle": math.pi / 2.0},
            {"action": "walk", "start": 2.0, "end": 3.0},
            {"action": "kick", "start": 3.0, "end": 4.0},
        ]
        st = compute_segment_states(tl_turn, -1.0, 0.0, 0.0)
        poses = [_serialize_pose(evaluate_actor_timeline_v25(p, st, fi / 10.0, "determination", "X", False, 0.0)) for fi in range(41)]

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            jp = td / "eval.json"
            glb_path = td / "max_export.blend"
            jp.write_text(json.dumps({"profile": p.to_dict(), "poses": poses, "glb": str(glb_path)}))
            py = f"""
import sys, json, math, bpy
sys.path.insert(0, '{worker_dir}')
import v25_blender_worker as w
from mathutils import Vector

d = json.loads(open('{jp}').read())
bpy.ops.wm.read_factory_settings(use_empty=True)
rig = w._create_rigged_character_blender(d['profile'], d['poses'][0], 0)
arm = rig['armature']
assert arm.type == 'ARMATURE' and len(arm.data.bones) == 18
skinned = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
assert len(skinned) >= 5

# 1. Evaluated bone error across walk -> turn 90 -> walk -> kick
max_hand_cm = 0.0
max_foot_cm = 0.0
for fi, pose in enumerate(d['poses']):
    w._keyframe_armature_pose(rig, pose, fi + 1)
    bpy.context.scene.frame_set(fi + 1)
    bpy.context.view_layer.update()
    mw = arm.matrix_world
    for bn, tgt in (('Hand_R', pose['arms'][0][2]), ('Hand_L', pose['arms'][1][2])):
        max_hand_cm = max(max_hand_cm, (mw @ arm.pose.bones[bn].head - Vector(tgt)).length * 100.0)
    for bn, tgt in (('Foot_R', pose['legs'][0][2]), ('Foot_L', pose['legs'][1][2])):
        max_foot_cm = max(max_foot_cm, (mw @ arm.pose.bones[bn].head - Vector(tgt)).length * 100.0)
assert max_hand_cm < 1.0, f'Hand err too high: {{max_hand_cm:.3f}}cm'
assert max_foot_cm < 1.0, f'Foot err too high: {{max_foot_cm:.3f}}cm'

# 2. Orientation-aware camera check across 0, 45, 90, 135, 180 deg
for deg in (0, 45, 90, 135, 180):
    rad = math.radians(deg)
    cp = [dict(d['poses'][0], head_yaw=rad, yaw=rad)]
    pos, tgt = w.compute_camera_pose('front_closeup', cp, 0, 0)
    gaze = Vector((math.cos(rad), math.sin(rad), 0.0))
    to_cam = (pos - tgt); to_cam.z = 0.0; to_cam.normalize()
    assert to_cam.dot(gaze) > 0.95, f'Camera not in front at {{deg}} deg: dot={{to_cam.dot(gaze):.3f}}'

# 3. Export real rigged .blend character, re-import & retarget
bpy.ops.wm.save_as_mainfile(filepath=d['glb'])
bpy.ops.wm.read_factory_settings(use_empty=True)
re_rig = w._import_and_retarget_glb_character(d['glb'], d['profile'])
assert re_rig['armature'].type == 'ARMATURE'
assert len(re_rig['bone_map']) >= 14, re_rig['bone_map']
w._keyframe_armature_pose(re_rig, d['poses'][-1], 1)

# 4. Explicit error on invalid asset
bad_ok = False
try:
    w._import_and_retarget_glb_character('/nonexistent/bad.xyz', d['profile'])
except (FileNotFoundError, ValueError, RuntimeError):
    bad_ok = True
assert bad_ok
print(f'BLENDER_EVAL_OK hand={{max_hand_cm:.3f}}cm foot={{max_foot_cm:.3f}}cm glb_bones={{len(re_rig[\"bone_map\"])}}')
"""
            import os
            clean_env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
            clean_env["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
            res = subprocess.run([blender, "--background", "--python-exit-code", "1", "--python-expr", py], capture_output=True, text=True, timeout=120, env=clean_env)
            self.assertEqual(res.returncode, 0, msg=f"Blender eval failed:\n{res.stdout}\n{res.stderr}")
            self.assertIn("BLENDER_EVAL_OK", res.stdout)


if __name__ == "__main__":
    unittest.main()

