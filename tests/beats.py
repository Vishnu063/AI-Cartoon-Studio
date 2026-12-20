import unittest
from autoplan import plan

class Beats(unittest.TestCase):
    def test_phone(self):
        line="A frightened boy runs into his house, closes the door, picks up his phone and calls his father."
        shots=plan({"topic":line+"\nDad: Are you okay?"})["shots"]
        self.assertEqual(" ".join(s["text"] for s in shots[:-1]),line)
        self.assertEqual([s["action"] for s in shots[:3]],["run","close door","pick up phone"])
        self.assertEqual(shots[3]["call"],"lead mobile")
        self.assertEqual(shots[4]["call"],"other mobile")

    def test_table(self):
        shots=plan({"topic":"The child picks up a cup. He smiles. He puts down the cup."})["shots"]
        self.assertEqual(shots[1]["prop"],"held cup")
        self.assertEqual(shots[2]["action"],"put down cup")
