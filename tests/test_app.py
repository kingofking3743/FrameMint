import io
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
import app
import cv2
from render import render
from vision import prepare


class Studio(unittest.TestCase):
    def setUp(self):
        self.opts = dict(duration=10, ratio='1:1', style='mist', music=False,
                         cutout=False, name='', tagline='', cta='')
        self.images = []
        for color in ['red','green','blue','gold']:
            out = io.BytesIO()
            Image.new('RGB',(180,100),color).save(out,'PNG')
            self.images.append(out.getvalue())

    def wire(self, images):
        meta = json.dumps(dict(self.opts,sizes=list(map(len,images)))).encode()
        return len(meta).to_bytes(4,'big')+meta+b''.join(images)

    def test_four_images(self):
        self.assertEqual(app.parse(self.wire(self.images)), (self.images,self.opts))

    def test_bad_payload(self):
        for data in (self.wire([]),self.wire(self.images)[:-1],self.wire(self.images*2)):
            with self.assertRaises(ValueError):
                app.parse(data)
        self.opts['duration']=999
        with self.assertRaises(ValueError):
            app.parse(self.wire(self.images))

    def test_clear_image(self):
        stream=io.BytesIO()
        Image.new('RGBA',(90,90)).save(stream,'PNG')
        with self.assertRaises(ValueError):
            prepare(stream.getvalue())

    def test_actual_video(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'square.mp4'
            render(self.images,self.opts,path)
            video=cv2.VideoCapture(str(path))
            try:
                self.assertEqual(video.get(cv2.CAP_PROP_FRAME_COUNT),240)
                self.assertEqual(video.get(cv2.CAP_PROP_FPS),24)
                for i, color in enumerate(['red','green','blue','gold']):
                    video.set(cv2.CAP_PROP_POS_FRAMES,60*i+32)
                    ok, frame = video.read()
                    self.assertTrue(ok)
                    self.assertEqual(frame.shape,(960,960,3))
                    rgb = frame[540,480,::-1]
                    expected = Image.new('RGB',(1,1),color).getpixel((0,0))
                    self.assertLess(max(abs(int(a)-b) for a,b in zip(rgb,expected)),12)
            finally:
                video.release()


if __name__=='__main__':
    unittest.main()
