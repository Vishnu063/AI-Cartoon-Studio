import unittest
import image_motion
from unittest.mock import patch
import segment18


class Hybrid(unittest.TestCase):
    def setUp(self):
        self.graph = {
            "1":dict(class_type="LoadImage",inputs=dict(image="original.png")),
            "2":dict(class_type="CLIPTextEncode",inputs=dict(text="old")),
            "3":dict(class_type="CLIPTextEncode",inputs=dict(text="negative")),
            "4":dict(class_type="WanImageToVideo",inputs=dict(start_image=["1",0],positive=["2",0],negative=["3",0]))
        }

    def test_bind(self):
        graph,*_ = image_motion._validate(dict(workflow=self.graph,wan=True,prompt="kick",image="data:image/png;base64,YQ=="))
        output=image_motion._replace(graph,"new.png","kick")
        self.assertEqual(output["1"]["inputs"]["image"],"new.png")
        self.assertEqual(output["2"]["inputs"]["text"],"kick")
        self.assertEqual(output["3"]["inputs"]["text"],"negative")
        self.assertEqual(self.graph["2"]["inputs"]["text"],"old")

    def test_shared_encoder(self):
        self.graph["4"]["inputs"]["negative"]=["2",0]
        with self.assertRaises(ValueError):
            image_motion.bind_wan(self.graph)

    @patch.dict("os.environ",{"STUDIO_SAM2_MODEL":""})
    def test_missing_model(self):
        with self.assertRaisesRegex(ValueError,"STUDIO_SAM2_MODEL"):
            segment18.segment({})

    def test_wan_length(self):
        for seconds,length in [(1,17),(2.5,41),(10,81)]:
            graph=image_motion.wan19(False,seconds)
            cond=next(n["inputs"] for n in graph.values() if n["class_type"]=="WanImageToVideo")
            self.assertEqual(cond["length"],length)
        with self.assertRaises(ValueError):
            image_motion.wan19(False,-1)

    def test_builtin_wan(self):
        for tall in (False,True):
            graph,*_ = image_motion._validate(dict(builtin=True,portrait=tall,prompt="kick",image="data:image/png;base64,YQ=="))
            bound = image_motion._replace(graph,"max.png","kick")
            nodes = {n["class_type"]:n["inputs"] for n in bound.values()}
            self.assertEqual(nodes["LoadImage"]["image"],"max.png")
            self.assertEqual(nodes["WanImageToVideo"]["width"],480 if tall else 832)
            self.assertEqual(nodes["SaveVideo"]["format"],"mp4")
            for key, node in bound.items():
                for value in node["inputs"].values():
                    if isinstance(value,list):
                        self.assertIn(value[0],bound)
                        self.assertLess(int(value[0]),int(key))
