import base64, io, threading
from unittest.mock import patch
from PIL import Image
import image_cache
import unittest, test_web_backend

class ArtworkTests(unittest.TestCase):
    setUp=test_web_backend.WebBackendTests.setUp
    ok=test_web_backend.WebBackendTests.ok
    wait=test_web_backend.WebBackendTests.wait
    scan=test_web_backend.WebBackendTests.scan
    def test_real_local_artwork_sizes_cache_and_refresh(self):
        self.scan();p=self.root/'workshop'/'1234567890'/'preview.png'
        Image.new('RGB',(960,720),'red').save(p)
        def get(kind):
            v=self.ok(self.api.thumbnail(self.a,kind));return Image.open(io.BytesIO(base64.b64decode(v.split(',',1)[1])))
        self.assertEqual(get('list').size,(128,96));self.assertEqual(get('cover').size,(640,480))
        folder=self.root/'appdata'/'WH3LM'/'artwork_v1';self.assertEqual(len(list(folder.glob('*.jpg'))),2)
        image_cache._encoded.cache_clear()
        with patch('PIL.Image.open',side_effect=AssertionError('cache should avoid original decode')):
            v=self.ok(self.api.thumbnail(self.a,'list'));self.assertTrue(v.startswith('data:image/jpeg;base64,'))
        Image.new('RGB',(800,600),'blue').save(p);self.assertGreater(get('list').getpixel((0,0))[2],200)
        self.assertEqual(self.ok(self.api.thumbnail(self.b,'list')),'')
    def test_artwork_does_not_hold_api_lock(self):
        self.scan();started=threading.Event();release=threading.Event();detail_done=threading.Event()
        def fake(*args):started.set();release.wait(3);return ''
        with patch('image_cache.artwork',side_effect=fake):
            t=threading.Thread(target=self.api.thumbnail,args=(self.a,'list'));t.start()
            try:
                self.assertTrue(started.wait(1));d=threading.Thread(target=lambda:(self.api.detail(self.a),detail_done.set()));d.start();self.assertTrue(detail_done.wait(1),'detail blocked by artwork')
            finally:release.set();t.join();d.join()
