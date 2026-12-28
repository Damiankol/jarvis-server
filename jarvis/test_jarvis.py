import os,unittest,io,json,base64,wave
from unittest.mock import patch
import jarvis as j
class Tests(unittest.TestCase):
 def setUp(self):
  p=patch.dict(os.environ,dict(PHONE_TOKEN='z'*32,HA_TOKEN='fake',HA_URL='https://home.invalid',TEMP_ID='sensor.temp',LIGHT_ID='light.test',GEMINI_MODEL='test',GEMINI_KEY='fake',ENABLE_LIGHT='no'))
  p.start();self.addCleanup(p.stop)
 def call(self,path='/status',token='z'*32):
  b=bytes(8000)
  return json.loads(j.app(dict(HTTP_AUTHORIZATION='Bearer '+token,PATH_INFO=path,REQUEST_METHOD='POST',CONTENT_LENGTH=str(len(b)),**{'wsgi.input':io.BytesIO(b)}),lambda s,h:setattr(self,'code',s))[0])['answer']
 def test_diagnostics(self):
  with patch.object(j,'ha',return_value={'message':'API running.','private':42}) as ha:
   self.assertEqual(j.diagnostics(),dict(ha=True,geminiConfigured=True))
   ha.assert_called_once_with('')
 def test_diagnostics_offline(self):
  with patch.dict(os.environ,{'GEMINI_KEY':''}),patch.object(j,'ha',side_effect=TimeoutError('sensitive')):
   self.assertEqual(j.diagnostics(),dict(ha=False,geminiConfigured=False))
 def test_diagnostics_unexpected(self):
  with patch.object(j,'ha',return_value={'message':'Unauthorized'}):
   self.assertFalse(j.diagnostics()['ha'])
 def test_denied(self):
  self.call(token='wrong');self.assertIn('401',self.code)
 def test_status(self):
  with patch.object(j,'ha',side_effect=[{'state':'off'},{'state':'21.5','attributes':{'unit_of_measurement':'°C'}}]):
   self.assertIn('21,5',self.call())
 def test_voice_readonly(self):
  with patch.object(j,'api',return_value={'candidates':[{'content':{'parts':[{'text':'on'}]}}]}) as api:
   self.assertIn('tylko odczyt',self.call('/voice'))
   raw=api.call_args.args[2]['contents'][0]['parts'][1]['inlineData']['data']
   with wave.open(io.BytesIO(base64.b64decode(raw))) as wav:self.assertEqual(wav.getframerate(),16000)
   self.assertEqual(api.call_count,1)
 def test_allowlist(self):
  with patch.object(j,'ha') as ha:
   self.assertIn('Nie rozpoznano',j.action('unlock'));ha.assert_not_called()
 def test_command(self):
  os.environ['ENABLE_LIGHT']='yes'
  with patch.object(j,'ha',side_effect=[[],{'state':'on'},{'state':'on'}]) as ha:
   self.assertIn('włączone',j.action('on'));self.assertEqual(ha.call_args_list[0].args,('services/light/turn_on',{'entity_id':'light.test'}))
 def test_unconfirmed(self):
  os.environ['ENABLE_LIGHT']='yes'
  with patch.object(j,'ha',return_value={'state':'off'}),patch.object(j.time,'sleep'):
   self.assertIn('nie potwierdził',j.action('on'))
if __name__=='__main__':unittest.main()
