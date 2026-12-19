"""Manual story import and offline camera choices."""
import unittest
from autoplan import plan


class Story(unittest.TestCase):
    def test_building(self):
        lines = ["A child runs into a tall building.", "The child waves.", "His father smiles."]
        shots = plan(dict(topic=" ".join(lines)))["shots"]
        self.assertEqual([s["text"] for s in shots], lines)
        self.assertEqual([s["place"] for s in shots], ["lobby"] * 3)
        self.assertEqual([s["shotCamera"] for s in shots], ["arrival", "lead close", "partner close"])
        self.assertEqual(shots[2]["reply"], "smile")
        self.assertTrue(all(s["other"] == "Orange hat" for s in shots))

    def test_dialogue(self):
        shots = plan(dict(topic="**Dad:** Hello?\nKid: I'm here!"))["shots"]
        self.assertEqual([s["text"] for s in shots], ["Hello?", "I'm here!"])
        self.assertEqual([s["castVoice"] for s in shots], ["Parent", "Bright"])

    def test_cue(self):
        shots = plan(dict(topic="[A child waves in a lobby] Kid: Hi, Dad!\n[Dad smiles] Dad: Hey!"))["shots"]
        self.assertEqual([s["text"] for s in shots], ["Hi, Dad!", "Hey!"])
        self.assertEqual(shots[0]["action"], "wave")
        self.assertEqual(shots[1]["reply"], "smile")
        self.assertEqual(shots[1]["place"], "lobby")

    def test_no_rewrite(self):
        line = "i go, then i turn and wave"
        self.assertEqual(plan(dict(topic="Narrator: "+line))["shots"][0]["text"], line)

    def test_incomplete(self):
        with self.assertRaises(ValueError):
            plan(dict(topic="[the child runs]"))


if __name__ == "__main__":
    unittest.main()
