"""Automated regression tests for AI Cartoon Studio V24."""
import unittest

import numpy as np

import v24_audio
import v24_camera
import v24_motion
import v24_rig_backend
import v24_vfx
from v23_profiles import get_profile


class V24RegressionTests(unittest.TestCase):
    def test_audio_stack_kokoro_and_rhubarb_detected(self):
        st = v24_audio.detect_audio_stack()
        self.assertTrue(st["kokoro"])
        self.assertTrue(st["rhubarb"])
        self.assertEqual(st["voice_engine"], "kokoro-onnx")
        self.assertEqual(st["lipsync_engine"], "rhubarb-phonetic")

    def test_rig_backend_interface(self):
        rb = v24_rig_backend.detect_rig_backends()
        self.assertTrue(rb["vtk_cel_fallback"])
        self.assertEqual(rb["active_backend"], "vtk_cel_v24")

    def test_emotion_acting_profiles_and_3q_turn(self):
        p = get_profile("arjun")
        sad = v24_motion.solve_actor_pose_v24(p, 1.0, 0.0, 0.0, 0.0, "talk_explain", 0.5, "sadness", "B", True, 0.0)
        ang = v24_motion.solve_actor_pose_v24(p, 1.0, 0.0, 0.0, 0.0, "talk_urgent", 0.5, "anger", "D", True, 0.0)
        self.assertNotAlmostEqual(sad["yaw"], 0.0, places=2)  # 3/4 turn applied!
        self.assertNotAlmostEqual(float(sad["head"][2]), float(ang["head"][2]), places=2)
        self.assertEqual(ang["mouth_shape"], "D")

    def test_unique_combat_combos_differ(self):
        c1 = v24_motion.COMBAT_COMBOS["dojo_spar"][0]
        c2 = v24_motion.COMBAT_COMBOS["clocktower_duel"][0]
        self.assertNotEqual([x["action"] for x in c1], [x["action"] for x in c2])

    def test_variable_shot_timeline_includes_reaction_cut(self):
        sc = {"cast": [{"name": "mira"}, {"name": "arjun"}], "camera_style": "dialogue"}
        dlg = [{"speaker": "mira", "start": 1.2, "actual_duration": 3.4}]
        shots = v24_camera.build_shot_timeline(sc, 10.0, dlg, [])
        types = [s["type"] for s in shots]
        self.assertIn("wide_est", types)
        self.assertIn("closeup_speaker", types)
        self.assertIn("reaction_listener", types)

    def test_lighting_and_event_vfx_preserve_shape(self):
        arr = np.full((120, 160, 3), 128, dtype=np.uint8)
        for preset in ("daylight", "sunset", "noir", "warm", "flashback", "night", "fantasy"):
            g = v24_vfx.apply_lighting_v24(arr, preset)
            self.assertEqual(g.shape, arr.shape)
            self.assertEqual(g.dtype, np.uint8)
        fx = v24_vfx.apply_event_vfx_v24(arr, 1.5, atmosphere="rain", speed_lines=True, impact_flash=0.8, dust_puff=0.7)
        self.assertEqual(fx.shape, arr.shape)


if __name__ == "__main__":
    unittest.main()
