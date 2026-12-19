"""Ensure the story planner works without a network."""
import unittest
from unittest.mock import patch
from autoplan import plan


class Planner(unittest.TestCase):
    @patch("socket.socket", side_effect=AssertionError("unexpected connection"))
    def test_local(self, _):
        shots = plan(dict(topic="Scene 1: A child runs into the lobby.\nNarrator: At last!"))["shots"]
        self.assertEqual(shots[0]["text"], "At last!")
        self.assertEqual(shots[0]["place"], "lobby")
        self.assertEqual(shots[0]["action"], "run")

    def test_limit(self):
        with self.assertRaises(ValueError):
            plan(dict(topic="Kid: Hi!\n" * 401))


    def test_sequence(self):
        from pathlib import Path
        rows = plan(dict(topic=(Path(__file__).resolve().parents[1] / "voyage.txt").read_text()))["shots"]
        self.assertEqual(len(rows), 9)
        self.assertEqual(rows[2]["prop"], "needle")
        self.assertEqual(rows[3]["camera"], "lead close")
        self.assertEqual(rows[5]["delivery"], "urgent")
        self.assertEqual(rows[6]["effect"], "squelch")
        self.assertTrue(all("[" not in row["text"] for row in rows))

    def test_dialogue(self):
        shots = plan(dict(topic="[deck | stand | worried] Lead: Where?\n[deck | point | serious] Other: Here."))["shots"]
        self.assertEqual(shots[0]["other"], "Orange hat")
        self.assertEqual(shots[1]["reply"], "point")
        self.assertEqual(shots[1]["camera"], "partner close")

    def test_invalid_direction(self):
        for line in ("[deck | chart | serious] Other: Hi", "[sea | wave | happy] Lead: Bye"):
            with self.assertRaisesRegex(ValueError, "Line 1"):
                plan(dict(topic=line))

    def test_long_script(self):
        self.assertEqual(len(plan(dict(topic="[deck | stand | happy] Narrator: A new day.\n"*400))["shots"]),400)


    def test_handoff(self):
        from pathlib import Path
        rows = plan(dict(topic=(Path(__file__).resolve().parents[1] / "relay.txt").read_text()))["shots"]
        self.assertEqual(rows[0]["setting"], "snow forest lake tower sunset")
        self.assertEqual(rows[1]["prop"], "ball")
        self.assertEqual(rows[2]["camera"], "two shot")
        self.assertEqual(rows[3]["action"], "return")
        self.assertEqual(rows[4]["prop"], "ball")

    def test_invalid_pass(self):
        with self.assertRaisesRegex(ValueError, "Reverse"):
            plan(dict(topic="[deck | pass | happy] Narrator: Here.\n"*2))

    def test_change_location(self):
        rows = plan(dict(topic="[world city | pass | happy] Narrator: Here.\n"
                               "[world city | smile | happy] Other: Thanks.\n"
                               "[world lake | stand | sad] Lead: Goodbye."))["shots"]
        self.assertEqual(rows[1]["prop"], "partner ball")
        self.assertEqual(rows[2]["prop"], "none")
        self.assertNotIn("other", rows[2])


if __name__ == "__main__":
    unittest.main()
