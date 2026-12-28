import io,json,unittest,os
from unittest.mock import patch
from PIL import Image
import documents as doc

class Documents(unittest.TestCase):
    def setUp(self):
        buf=io.BytesIO()
        Image.new('RGB',(140,200),'white').save(buf,'JPEG',exif=b'Exif\x00\x00private')
        self.image=doc.encode(buf.getvalue())
    def test_strip(self):
        self.assertNotIn(b'private',doc.clean(self.image))
    def test_reject(self):
        for v in ['abc',doc.encode(b'<script/>'),'x'*1800001]:
            with self.assertRaises(ValueError):doc.clean(v)
    def test_uncertain(self):
        rows=doc.parse(json.dumps(dict(suggestions=[dict(kind='bill',day='2027-02-29',cents=-4),dict(kind='event',day='2027-03-01',cents=200)])))['suggestions']
        self.assertEqual(rows[0]['day'],'')
        self.assertEqual([x['cents'] for x in rows],[0,0])
    def test_no_key(self):
        with patch.dict(os.environ,{'GEMINI_KEY':''}):
            self.assertIn('error',doc.analyze(self.image))
    def test_payload(self):
        with patch.dict(os.environ,{'GEMINI_KEY':'fake','GEMINI_MODEL':'test'}),patch.object(doc.jarvis,'api') as api:
            api.return_value=dict(candidates=[dict(content=dict(parts=[dict(text='{"suggestions":[]}')]))])
            self.assertEqual(doc.analyze(self.image),{'suggestions':[]})
            body=api.call_args.args[2]
            self.assertNotIn('tools',body)
            self.assertEqual(body['contents'][0]['parts'][1]['inlineData']['mimeType'],'image/jpeg')
            api.return_value={}
            self.assertIn('error',doc.analyze(self.image))
