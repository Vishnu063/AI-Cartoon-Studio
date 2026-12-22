"""Tests local FFmpeg import and the optional ComfyUI API contract."""
import json
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import image_motion


class ImageMotionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "test.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=160x90:rate=12:duration=1",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)], check=True)
            cls.clip = video.read_bytes()

    def test_extract(self):
        result = image_motion.extract(self.clip)
        self.assertEqual(len(result["frames"]), 12)
        self.assertEqual(result["duration"], 1)
        self.assertEqual(result["fps"], 12)
        self.assertTrue(all(f.startswith("data:image/jpeg;base64,") for f in result["frames"]))
        with self.assertRaises(ValueError):
            image_motion.extract(b"not video")

    def test_workflow(self):
        frame = image_motion.extract(self.clip)["frames"][0]
        workflow = {
            "1": {"class_type": "LoadImage", "inputs": {"image": "__STUDIO_IMAGE__"}},
            "2": {"class_type": "TextEncode", "inputs": {"text": "__STUDIO_PROMPT__"}},
            "3": {"class_type": "SaveVideo", "inputs": {}},
        }
        payload = dict(image=frame, workflow=workflow, prompt="Max jumps")
        visited = []
        clip = self.clip

        class FakeComfy(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, data):
                raw = data if isinstance(data, bytes) else json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                visited.append(self.path)
                if self.path == "/upload/image":
                    assert b"Content-Disposition: form-data" in raw
                    self.reply({"name": "test.jpg", "subfolder": "input"})
                else:
                    p = json.loads(raw)["prompt"]
                    assert p["1"]["inputs"]["image"] == "input/test.jpg"
                    assert p["2"]["inputs"]["text"] == "Max jumps"
                    self.reply({"prompt_id": "demo"})

            def do_GET(self):
                visited.append(self.path)
                if self.path.startswith("/history/"):
                    self.reply({"demo":{"status":{"completed":True}, "outputs":{"3":{"videos":[
                        {"filename":"clip.mp4","subfolder":"","type":"output"}]}}}})
                else:
                    self.reply(clip)

        with HTTPServer(("127.0.0.1",0),FakeComfy) as server:
            thread = threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                with patch.object(image_motion,"COMFY",f"http://127.0.0.1:{server.server_port}"):
                    job=image_motion.start(payload)
                    deadline=time.monotonic()+10
                    while time.monotonic()<deadline:
                        status=image_motion.status(job)
                        if status["state"] in ("done","failed"):
                            break
                        time.sleep(.1)
                    self.assertEqual(status["state"],"done",status)
                    self.assertEqual(len(status["frames"]),12)
                    self.assertEqual(visited[:3],["/upload/image","/prompt","/history/demo"])
                    self.assertTrue(visited[-1].startswith("/view?"))
                    with self.assertRaises(ValueError):
                        image_motion.start(dict(payload,workflow={"nodes":[]}))
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
