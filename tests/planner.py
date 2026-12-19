"""Exercise the Ollama protocol with a repeatable fixture, no model download."""

import io, json, unittest
from unittest.mock import patch
from production import write_story


class Planner(unittest.TestCase):
    def test_parts(self):
        requests = []

        def serve(req, timeout):
            payload = json.loads(req.data)
            requests.append(payload["prompt"])
            reply = [
                dict(
                    text=("word " * 22) + str(len(requests)),
                    action="talk",
                    place="home",
                )
                for _ in range(6)
            ]
            return io.BytesIO(
                json.dumps(dict(response=json.dumps(dict(scenes=reply)))).encode()
            )

        settings = dict(
            topic="Can you borrow tomorrow?",
            voice="en",
            model="fixture",
            places="home",
            actions="talk",
        )
        with patch("production.urlopen", serve):
            result = write_story(dict(settings, long=True))
            self.assertEqual((len(result), len(requests)), (48, 8))
            self.assertIn(result[5]["text"], requests[1])
            self.assertEqual(len(write_story(dict(settings, long=False))), 6)

    def test_reject_empty(self):
        with patch("production.urlopen", side_effect=lambda *a, **k: io.BytesIO(b"{}")):
            with self.assertRaises(ValueError):
                write_story(
                    dict(
                        topic="example",
                        long=True,
                        voice="en",
                        model="fixture",
                        places="home",
                        actions="talk",
                    )
                )


if __name__ == "__main__":
    unittest.main()
