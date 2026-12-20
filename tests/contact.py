import unittest
from pathlib import Path
from autoplan import plan


class Contact(unittest.TestCase):
    def test_signal(self):
        sample = Path(__file__).resolve().parents[1] / "signal.txt"
        shots = plan({"topic": sample.read_text()})["shots"]
        self.assertEqual([s["prop"] for s in shots], [
            "lead screen", "none", "partner screen", "none", "lead screen", "lead screen"])
        self.assertTrue(all(s["child"]=="lead" and s["other"] for s in shots))
        self.assertEqual(shots[2]["camera"], "partner close")
        self.assertEqual(len({s["setting"] for s in shots}), 1)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "Reverse"):
            plan({"topic": "[home | give phone | happy] Narrator: Here.\n"*2})

    def test_new_location(self):
        shots = plan({"topic": "Dad hands the child a phone. The child walks into school."})["shots"]
        self.assertEqual(shots[0]["action"], "return phone")
        self.assertNotIn("prop",shots[1])

    def test_contact(self):
        for a in ("high five","handshake","hug"):
            s = plan({"topic": f"[home | {a} | happy] Narrator: They meet."})["shots"][0]
            self.assertEqual(s["camera"], "two shot")
            self.assertTrue(s["other"])
