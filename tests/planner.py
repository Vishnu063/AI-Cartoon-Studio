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
            plan(dict(topic="Kid: Hi!\n" * 121))


if __name__ == "__main__":
    unittest.main()
