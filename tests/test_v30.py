"""Unit & integration regression tests for AI Cartoon Studio V30."""
from __future__ import annotations

import unittest
from pathlib import Path

from v30_engine import V30_QUALITY_MAP, V30_VERSION, run_v30_pipeline
from v30_importer import SUPPORTED_FORMATS, validate_character_asset
from v30_retarget import (
    evaluate_bone_mapping_coverage,
    map_humanoid_bones,
    retarget_pose_to_character,
)
from v30_story import compile_story_to_scene


class TestV30UniversalEngine(unittest.TestCase):
    def test_bone_mapping_mixamo_and_rigify(self):
        mixamo = [
            "mixamorig:Hips", "mixamorig:Spine", "mixamorig:Spine2", "mixamorig:Neck", "mixamorig:Head",
            "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand",
            "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
            "mixamorig:RightUpLeg", "mixamorig:RightLeg", "mixamorig:RightFoot",
            "mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "mixamorig:LeftFoot",
        ]
        bm = map_humanoid_bones(mixamo)
        cov = evaluate_bone_mapping_coverage(bm)
        self.assertTrue(cov["is_animatable"], f"Mixamo should be animatable: {cov}")
        self.assertEqual(cov["missing_required"], [])

    def test_retarget_preserves_ground_contact_for_different_heights(self):
        pose = {
            "root": [1.0, 2.0, 0.0],
            "hip": [1.0, 2.0, 0.90],
            "spine": [1.0, 2.0, 1.15],
            "chest": [1.0, 2.0, 1.38],
            "neck": [1.0, 2.0, 1.48],
            "head": [1.0, 2.0, 1.62],
            "arms": [([1.0, 1.8, 1.35], [1.0, 1.7, 1.10], [1.0, 1.65, 0.88])],
            "legs": [
                ([1.0, 1.9, 0.88], [1.0, 1.9, 0.48], [1.0, 1.9, 0.095]),
                ([1.0, 2.1, 0.88], [1.0, 2.1, 0.48], [1.0, 2.1, 0.095]),
            ],
        }
        tall = retarget_pose_to_character(pose, src_height_m=1.80, dst_height_m=2.16)
        short = retarget_pose_to_character(pose, src_height_m=1.80, dst_height_m=1.35)
        self.assertGreater(float(tall["head"][2]), float(pose["head"][2]))
        self.assertLess(float(short["head"][2]), float(pose["head"][2]))
        self.assertGreaterEqual(float(short["legs"][0][-1][2]), 0.0)

    def test_two_different_natural_language_stories_compile_differently(self):
        s1 = compile_story_to_scene(
            'Hero walks onto the rooftop at sunset. "Whoa, look at that city!" Hero sprints away.',
            characters=["max"], scene_id="s1",
        )
        s2 = compile_story_to_scene(
            'Hero waits on the quiet street. Suddenly a glowing core pulses! Hero blocks and runs.',
            characters=["max"], scene_id="s2",
        )
        self.assertEqual(s1["environment"], "rooftop")
        self.assertEqual(s2["environment"], "street")
        self.assertNotEqual(s1["duration"], s2["duration"])
        # Variable durations: not every shot shares the exact same duration
        durs1 = {round(sh["end"] - sh["start"], 2) for sh in s1["shots"]}
        self.assertGreater(len(durs1), 1)
        self.assertIn("vfx", s2)

    def test_importer_rejects_unsupported_and_missing_without_placeholders(self):
        self.assertIn(".glb", SUPPORTED_FORMATS)
        self.assertIn(".fbx", SUPPORTED_FORMATS)
        self.assertIn(".obj", SUPPORTED_FORMATS)
        r_miss = validate_character_asset("/tmp/does_not_exist_v30.glb")
        self.assertFalse(r_miss["valid"])
        with self.assertRaises(RuntimeError):
            run_v30_pipeline("Hero walks.", "/tmp/v30_test_fail", character_assets=["/tmp/does_not_exist_v30.glb"])

    def test_quality_modes_strictly_16_9_30fps(self):
        self.assertEqual(V30_VERSION, "v30.0")
        for mode, spec in V30_QUALITY_MAP.items():
            self.assertAlmostEqual(spec["width"] / spec["height"], 16.0 / 9.0, places=5, msg=mode)
            self.assertEqual(spec["fps"], 30, msg=mode)
        self.assertEqual((V30_QUALITY_MAP["production"]["width"], V30_QUALITY_MAP["production"]["height"]), (1920, 1080))
        self.assertTrue(Path("v30_app.html").is_file())


if __name__ == "__main__":
    unittest.main()
