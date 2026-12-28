import unittest,os,json,io
from unittest.mock import patch,MagicMock
import integrations as it
class IntegrationTests(unittest.TestCase):
 def test_context(self):
  def response(i,data):
   r=io.BytesIO(json.dumps(dict(id=i,result=data)).encode())
   r.headers={'Mcp-Session-Id':'hello'}
   return r
  opener=MagicMock()
  opener.open.side_effect=[response(1,{'protocolVersion':'2025-06-18'}),response(None,None),response(2,{'contents':[{'text':'lamp'}]}),io.BytesIO()]
  with patch.object(it.net,'build_opener',return_value=opener):
   self.assertEqual(it.snapshot({}),'lamp')
   req=opener.open.call_args_list[2].args[0]
   self.assertEqual(req.headers['Mcp-session-id'],'hello')
   self.assertEqual(json.loads(req.data)['method'],'resources/read')
 def test_gemini(self):
  with patch.dict(os.environ,{'GEMINI_KEY':'fake','GEMINI_MODEL':'test'}),patch.object(it.jarvis,'api',return_value={'candidates':[{'content':{'parts':[{'text':'ok'}]}}]}) as api:
   self.assertEqual(it.answer('test','lamp'),'ok')
   self.assertIn('lamp',api.call_args.args[2]['contents'][0]['parts'][0]['text'])
