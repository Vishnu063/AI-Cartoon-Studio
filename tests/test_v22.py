"""Automated regression tests for AI Cartoon Studio V22."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

import v22_audio
import v22_characters
import v22_engine


class V22RegressionTests(unittest.TestCase):
    def test_multi_kick_and_combo_sequencing(self):
        cfg = {
            "duration": 10.0,
            "characters": "Max, Villain",
            "movement": "Max approaches, raises his guard, dodges a punch, performs a flying kick, lands, speaks and delivers a final kick.",
            "partner_movement": "Villain guards, punches, blocks the flying kick, recovers and reacts to the final strike.",
            "camera": "Wide tracking shot, medium combat shot, dialogue close-up, wide impact shot.",
            "dialogue": "Max: Not today!",
        }
        plan = v22_engine.compile_scene(cfg)
        acts = [s["action"] for s in plan["lead_segments"]]
        self.assertIn("flying_kick", acts)
        self.assertIn("kick", acts)
        self.assertIn("dodge", acts)
        self.assertIn("talk", acts)
        p_acts = [s["action"] for s in plan["partner_segments"]]
        self.assertIn("block", p_acts, p_acts)
        self.assertIn("stagger", p_acts, p_acts)
        self.assertNotIn("flying_kick", p_acts, p_acts)
        self.assertNotIn("kick", p_acts, p_acts)
        self.assertEqual(len(plan["warnings"]), 0, plan["warnings"])

    def test_unsupported_instruction_reported_not_ignored(self):
        plan = v22_engine.compile_scene({
            "duration": 6.0,
            "movement": "Max walks, teleports through a black hole, punches",
            "camera": "wide tracking, quantum camera spin",
        })
        self.assertTrue(any("teleports" in w.lower() for w in plan["warnings"]), plan["warnings"])
        self.assertTrue(any("quantum" in w.lower() for w in plan["warnings"]), plan["warnings"])

    def test_structured_script_parser(self):
        script = """**Scene 1 — Rooftop Fight**
**Duration:** 10 seconds
**Characters:** Max, Villain
**Background:** Sunset rooftop
**Movement:** Max approaches, raises his guard, dodges a punch, performs a flying kick, lands, speaks and delivers a final kick.
**Partner movement:** Villain guards, punches, blocks the flying kick, recovers and reacts to the final strike.
**Camera:** Wide tracking shot, medium combat shot, dialogue close-up, wide impact shot.
**Dialogue:** Max: Not today!
**Voice:** Natural American English."""
        cfg = v22_engine.parse_structured_script(script)
        self.assertEqual(cfg["duration"], 10.0)
        self.assertIn("flying kick", cfg["movement"].lower())
        self.assertEqual(cfg["dialogue"], "Max: Not today!")

    def test_bone_lengths_floor_clearance_foot_planting_and_300_frames(self):
        plan = v22_engine.compile_scene({
            "duration": 10.0,
            "characters": "Max, Villain",
            "movement": "Max approaches, raises his guard, dodges a punch, performs a flying kick, lands, speaks and delivers a final kick.",
            "partner_movement": "Villain guards, punches, blocks the flying kick, recovers and reacts to the final strike.",
            "camera": "Wide tracking shot, medium combat shot, dialogue close-up, wide impact shot.",
            "dialogue": "Max: Not today!",
        })
        sim = v22_engine.simulate_timeline(plan, 30)
        metrics = v22_engine.validate_simulation(plan, sim)
        self.assertEqual(metrics["total_frames"], 300)
        self.assertLess(metrics["max_bone_error_m"], 0.002)
        self.assertGreaterEqual(metrics["min_ankle_clearance_m"], -0.001)
        self.assertLess(metrics["max_planted_foot_slide_m"], 0.002)
        self.assertGreaterEqual(metrics["collisions"], 1, "Expected at least one detected collision in combat scene")

    def test_walk_run_turn_jump_fall_recover_stability(self):
        plan = v22_engine.compile_scene({
            "duration": 8.0,
            "characters": "Max",
            "movement": "walk, run, turn, jump, fall, recover",
            "camera": "wide tracking",
        })
        sim = v22_engine.simulate_timeline(plan, 24)
        metrics = v22_engine.validate_simulation(plan, sim)
        self.assertEqual(metrics["total_frames"], 192)
        self.assertLess(metrics["max_bone_error_m"], 0.002)
        self.assertGreaterEqual(metrics["min_ankle_clearance_m"], -0.001)
        self.assertLess(metrics["max_planted_foot_slide_m"], 0.002)

    def test_audio_lipsync_distinct_shapes_and_non_speaker_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav, tracks, report = v22_audio.build_soundtrack(
                duration=4.0,
                fps=30,
                dialogue_events=[{"speaker": "max", "text": "Not today!", "start": 0.5, "voice_role": "Young"}],
                collision_events=[{"frame": 75, "time": 2.5, "blocked": False, "strength": 1.0}],
                motion_sfx_events=[{"kind": "footstep", "time": 0.2}],
                tmp_dir=Path(tmp),
                music=True,
            )
            self.assertTrue(wav.is_file() and wav.stat().st_size > 1000)
            max_shapes = set(tracks.get("max", []))
            self.assertGreaterEqual(len(max_shapes), 2, f"Expected multiple mouth shapes, got {max_shapes}")
            self.assertNotIn("villain", tracks)
            self.assertEqual(report["collision_sfx_count"], 1)

    def test_character_specs_reusable(self):
        m = v22_characters.get_character_spec("Max")
        v = v22_characters.get_character_spec("Villain")
        self.assertNotEqual(m.id, v.id)
        self.assertEqual(m.hoodie_color[0] > m.hoodie_color[2], True)  # mustard yellow


if __name__ == "__main__":
    unittest.main()
