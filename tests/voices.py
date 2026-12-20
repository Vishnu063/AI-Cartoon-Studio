"""Exercise de-essing and stereo mastering with repeatable speech stand-ins."""
import os
import tempfile
import unittest
import wave
from unittest.mock import patch

import numpy as np
import soundtrack as audio


class VoiceTest(unittest.TestCase):
    def test_deesser(self):
        t = np.arange(48000) / 48000
        low = 0.2 * np.sin(2 * np.pi * 250 * t)
        high = 0.2 * np.sin(2 * np.pi * 9000 * t)
        self.assertLess(np.std(audio.soften_sibilance(low) - low), 0.001)
        self.assertLess(np.std(audio.soften_sibilance(high)), 0.65 * np.std(high))
        self.assertTrue(np.isfinite(audio.soften_sibilance(low[:7777])).all())

    def test_audio_shapes(self):
        t = np.arange(1600) / 48000
        line = np.concatenate([np.zeros_like(t), 0.2 * np.sin(2*np.pi*9000*t),
                               0.2 * np.sin(2*np.pi*500*t), np.zeros_like(t)])
        shapes = audio.speech_shapes(line)
        self.assertEqual(len(shapes), 4)
        self.assertEqual(shapes[:2], "XG")
        self.assertEqual(shapes[2], "E")  # smooth, low-frequency vowel estimate
        self.assertEqual(shapes[3], "X")

    def test_effect_delay(self):
        empty = np.zeros(48000)
        s = dict(effect="knock",effectDelay=.35)
        mixed,_ = audio.arrange(s,empty,0,"Off",True)
        self.assertEqual(np.max(np.abs(mixed[:16000])),0)
        self.assertGreater(np.max(np.abs(mixed[18000:])),.01)

    def test_roles_and_mix(self):
        roles = ["Narrator", "Parent", "Bright", "Young"]
        shots = [dict(text="Hello", castVoice=role) for role in roles]
        shots[0]["voiceDelay"]=.5
        tone = np.sin(np.arange(24000) * 0.06) * 0.1
        old = os.getcwd()
        audio.synth.cache_clear()
        try:
            with tempfile.TemporaryDirectory() as folder, patch.object(
                audio, "engine"
            ) as model, patch.object(
                audio, "capabilities", return_value=dict(kokoro=True, mixer=True)
            ), patch.object(audio.shutil, "which", return_value=None):
                os.chdir(folder)
                model.return_value.create.return_value = tone, 24000
                result = audio.mix(dict(shots=shots, voice="kokoro", score="Off", effects=False))
                self.assertEqual(result["shots"][0]["frames"]-result["shots"][1]["frames"],15)
                self.assertEqual(result["shots"][0]["mouth"][:18],"X"*18)
                self.assertEqual([c.kwargs["voice"] for c in model.return_value.create.call_args_list],
                                 [audio.VOICES[r] for r in roles])
                with wave.open("track.wav") as f:
                    self.assertEqual((f.getframerate(), f.getnchannels()), (48000, 2))
                    self.assertAlmostEqual(f.getnframes() / 1600,
                                           sum(s["frames"] for s in result["shots"]), delta=1)
        finally:
            os.chdir(old)
            audio.synth.cache_clear()


if __name__ == "__main__":
    unittest.main()
