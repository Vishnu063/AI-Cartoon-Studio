"""Prompt routing and actor assignment without a running Ollama instance."""
import io
import json
import unittest
from unittest.mock import patch

import autoplan


class Auto(unittest.TestCase):
    def test_building(self):
        shots = autoplan.stage("Create a video about a child who runs into a tall building and waves. His father smiles.")
        self.assertEqual([s["place"] for s in shots], ["lobby"] * 3)
        self.assertEqual(shots[0]["action"], "run")
        self.assertEqual(shots[1]["action"], "wave")
        self.assertEqual(shots[2]["reply"], "smile")
        self.assertEqual(shots[2]["other"], "Orange hat")
        self.assertEqual(shots[2]["child"], "lead")

    @patch("autoplan.local_writer", side_effect=AssertionError("Scripts should skip AI"))
    def test_dialogue(self, _):
        data = autoplan.plan(dict(topic="Dad: Hello?\nKid: I'm here!"))
        self.assertEqual(data["source"], "Script")
        self.assertEqual([s["text"] for s in data["shots"]], ["Hello?", "I'm here!"])
        self.assertEqual([s["castVoice"] for s in data["shots"]], ["Parent", "Bright"])

    @patch("autoplan.urlopen", side_effect=OSError("offline"))
    def test_no_action_required(self, _):
        result = autoplan.plan(dict(topic="A lonely boy at night."))
        self.assertEqual(result["shots"][0]["sky"], "midnight")
        self.assertEqual(result["source"], "Offline staging")

    def test_model_selection(self):
        models = {"models": [{"name":"llama3.2:3b"}]}
        with patch("autoplan.urlopen",return_value=io.BytesIO(json.dumps(models).encode())), \
             patch("production.write_story",return_value=[{"text":"Ready."}]) as writer:
            self.assertEqual(autoplan.plan(dict(topic="A rescue."))["source"], "llama3.2:3b")
            self.assertTrue(writer.call_args.args[0]["cinematic"])

    @patch("autoplan.local_writer", return_value="qwen2.5:3b")
    @patch("production.write_story", side_effect=ValueError("bad output"))
    def test_failed_model(self, *_):
        result = autoplan.plan(dict(topic="A boy enters a building."))
        self.assertEqual(result["shots"][0]["place"], "lobby")
        self.assertIn("offline staging", result["source"])


if __name__ == "__main__":
    unittest.main()
