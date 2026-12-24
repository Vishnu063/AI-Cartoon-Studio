"""Run PYTHONPATH=.:tests python -m unittest quality17."""
import base64
import json
import subprocess
import unittest

import image_motion
import soundtrack


class Quality17(unittest.TestCase):
    def test_import(self):
        for size in [(1920,1080),(1080,1920)]:
            raw = subprocess.check_output([
                "ffmpeg","-v","error","-f","lavfi","-i",
                f"color=size={size[0]}x{size[1]}:rate=30:duration=0.2",
                "-threads","2","-c:v","libx264","-movflags","frag_keyframe+empty_moov",
                "-f","mp4","pipe:1"])
            clip = image_motion.extract(raw, hd=True)
            self.assertEqual((clip["fps"],len(clip["frames"])), (30,6))
            frame = base64.b64decode(clip["frames"][0].split(",")[1])
            stream = json.loads(subprocess.check_output([
                "ffprobe","-v","error","-show_streams","-of","json","pipe:0"],input=frame))["streams"][0]
            self.assertEqual((stream["width"],stream["height"]),size)

    def test_hit_schedule(self):
        import numpy as np
        voice = np.zeros(2*soundtrack.RATE,dtype=np.float32)
        shot = dict(effect="impact",hitTimes17=[.75],ambience="none")
        mix,_ = soundtrack.arrange(shot,voice,0,"Off",True)
        self.assertFalse(mix[:int(1.46*soundtrack.RATE)].any())
        self.assertTrue(mix[int(1.48*soundtrack.RATE):].any())
        shot["hitTimes17"]=[]
        self.assertFalse(soundtrack.arrange(shot,voice,0,"Off",True)[0].any())
