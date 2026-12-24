"""Automated regression tests for AI Cartoon Studio V23."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import v23_environments
import v23_episode
import v23_hybrid
import v23_profiles


class V23RegressionTests(unittest.TestCase):
    def test_character_profiles_and_10_expressions(self):
        for key in ("max", "kid_max", "villain", "luna", "dad", "moretti", "officer"):
            p = v23_profiles.get_profile(key)
            d = p.to_dict()
            self.assertEqual(d["id"], key)
        self.assertGreaterEqual(len(v23_profiles.EXPRESSIONS_V23), 10)
        for req in ("happiness", "sadness", "anger", "fear", "surprise", "confusion", "confidence", "determination"):
            self.assertIn(req, v23_profiles.EXPRESSIONS_V23)

    def test_parabolic_jump_physics(self):
        self.assertEqual(v23_episode.parabolic_jump_height(0.10, 0.20, 0.80, 0.72), 0.0)
        self.assertAlmostEqual(v23_episode.parabolic_jump_height(0.50, 0.20, 0.80, 0.72), 0.72, places=4)
        self.assertEqual(v23_episode.parabolic_jump_height(0.90, 0.20, 0.80, 0.72), 0.0)

    def test_swept_collision_hits_and_no_false_positive_on_miss(self):
        hit, pt = v23_episode.swept_segment_sphere_hit(
            np.array([-1.0, 0.0, 1.0]), np.array([1.0, 0.0, 1.0]),
            np.array([0.0, 0.0, 1.0]), 0.3,
        )
        self.assertTrue(hit)
        self.assertAlmostEqual(float(pt[0]), 0.0, places=3)
        miss, _ = v23_episode.swept_segment_sphere_hit(
            np.array([-1.0, 0.0, 1.0]), np.array([1.0, 0.0, 1.0]),
            np.array([0.0, 2.0, 1.0]), 0.3,
        )
        self.assertFalse(miss)

    def test_image_segmentation_and_auto_joints(self):
        im = Image.new("RGB", (200, 300), (255, 255, 255))
        d = ImageDraw.Draw(im)
        d.ellipse([60, 20, 140, 100], fill=(20, 20, 30))
        d.rectangle([70, 100, 130, 220], fill=(230, 170, 40))
        cut, rep = v23_hybrid.segment_character_rgba(im, tolerance=30)
        self.assertTrue(rep["background_removed"])
        self.assertLess(cut.width, 200)
        joints = v23_hybrid.detect_joints_auto(cut, {"head": (0.5, 0.14)})
        self.assertEqual(joints["head"], (0.5, 0.14))
        parts = v23_hybrid._slice_cutout(cut, joints)
        self.assertIn("head", parts)
        self.assertIn("arm_r", parts)

    def test_color_grading_preserves_shape_and_dtype(self):
        arr = np.full((60, 80, 3), 120, dtype=np.uint8)
        for grade in ("neutral", "sunset", "noir", "flashback", "warm", "neon"):
            out = v23_environments.apply_color_grade(arr, grade)
            self.assertEqual(out.shape, arr.shape)
            self.assertEqual(out.dtype, np.uint8)

    def test_scene_cache_key_deterministic_and_sensitive(self):
        s1 = {"id": "a", "mode": "rigged_3d", "duration": 10.0}
        s2 = {"id": "a", "mode": "rigged_3d", "duration": 10.0}
        s3 = {"id": "a", "mode": "rigged_3d", "duration": 12.0}
        self.assertEqual(v23_episode.scene_cache_key(s1, "draft"), v23_episode.scene_cache_key(s2, "draft"))
        self.assertNotEqual(v23_episode.scene_cache_key(s1, "draft"), v23_episode.scene_cache_key(s3, "draft"))

    def test_story_timelines_structure(self):
        s30 = v23_episode.story_30s_scenes()
        s60 = v23_episode.story_60s_scenes()
        self.assertEqual(sum(s["duration"] for s in s30), 30.0)
        self.assertEqual(sum(s["duration"] for s in s60), 60.0)


if __name__ == "__main__":
    unittest.main()
