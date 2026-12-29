import sqlite3,unittest,json
from unittest.mock import patch,MagicMock
import assistant as a,pairing

class Family(unittest.TestCase):
 def setUp(self):
  self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close);pairing.setup(self.db)
  self.h=['Bearer '+x*43 for x in 'xy']
  for i,name in enumerate(['A','B'],1):
   self.db.execute('insert into phones(label,created,hash) values(?,1,?)',(name,pairing.digest(self.h[i-1][7:])))
   a.admin(self.db,dict(op='createProfile',name=name))
   a.admin(self.db,dict(op='bindProfile',phone=i,profile=i))
 def say(self,s,i=0):return a.execute(self.db,self.h[i],dict(op='talk',text=s))['answer']
 def test_isolation(self):
  self.say('Zapamiętaj: klucz w szafie')
  self.assertNotIn('klucz',self.say('moje notatki',1))
  self.assertIn('klucz',self.say('Znajdź w notatkach klucz'))
  a.execute(self.db,self.h[1],dict(op='forget',id=1))
  self.assertIn('klucz',self.say('moje notatki'))
  self.say('Zapamiętaj dla rodziny: wyjazd o szóstej')
  self.assertIn('wyjazd',self.say('moje notatki',1))
 def test_revoked(self):
  self.db.execute('delete from phones')
  self.assertIn('error',a.execute(self.db,self.h[0],dict(op='memory')))
 def test_shopping(self):
  self.say('Dodaj do zakupów mleko i chleb.')
  self.say('Dopisz do zakupów mleko',1)
  self.assertEqual(self.say('Lista zakupów').count('mleko'),1)
  self.say('Kupiłam mleko.',1)
  self.assertEqual(self.say('Co mamy kupić?'),'chleb')
 def test_voice_primary(self):
  a.admin(self.db,dict(op='controlProfile',profile=1,allow=True))
  with patch.object(a,'pipeline') as pipe:
   def voice(command):
    pipe.reset_mock()
    pipe.side_effect=[command,'Otwieram rolety']
    return a.execute(self.db,self.h[0],dict(op='talk'),b'pcm')['answer']
   for cmd in ['Darwis, dodaj notatkę: otwórz rolety','Dodaj mleko i ser do listy zakupów','Dodaj do listy zakupów chleb','Dodaj notatkę','Dodaj do listy zakupów']:
    voice(cmd)
    pipe.assert_called_once_with('stt',b'pcm')
   self.assertIn('otwórz rolety',self.say('moje notatki'))
   self.assertNotIn('rolety',self.say('moje notatki',1))
   self.assertEqual(self.say('lista zakupów',1),'mleko, ser, chleb')
   self.assertEqual(voice('Jarvis, otwórz rolety w salonie'),'Otwieram rolety')
   self.assertEqual(pipe.call_count,2)
   pipe.assert_called_with('intent','otwórz rolety w salonie')
 def test_permission(self):
  with patch.object(a,'pipeline',return_value='OK') as p:
   self.say('włącz lampę');p.assert_not_called()
   a.admin(self.db,dict(op='controlProfile',profile=1,allow=True))
   self.say('Zapamiętaj: włącz lampę');p.assert_not_called()
   self.assertEqual(self.say('włącz lampę'),'OK');p.assert_called_once_with('intent','włącz lampę')
 def test_voice(self):
  with patch.object(a,'pipeline',return_value='Zapisz: rachunek') as p:
   a.execute(self.db,self.h[0],dict(op='talk'),b'abc')
   self.assertIn('rachunek',self.say('moje notatki'))
   p.assert_called_once_with('stt',b'abc')
 def test_frames(self):
  sock=MagicMock()
  sock.recv.side_effect=map(json.dumps,[dict(type='auth_required'),dict(type='auth_ok'),dict(event=dict(type='run-start',data=dict(runner_data=dict(stt_binary_handler_id=4)))),dict(event=dict(type='stt-end',data=dict(stt_output=dict(text='test'))))])
  with patch.dict(a.os.environ,SUPERVISOR_TOKEN='test'),patch.object(a.websocket,'create_connection',return_value=sock):
   self.assertEqual(a.pipeline('stt',b'pcm'),'test')
   self.assertEqual([x.args[0] for x in sock.send_binary.call_args_list],[b'\x04pcm',b'\x04'])

 def test_ha_intent(self):
  sock=MagicMock()
  sock.recv.side_effect=map(json.dumps,[dict(type='auth_required'),dict(type='auth_ok'),dict(event=dict(type='intent-end',data=dict(intent_output={'response':{'speech':{'plain':{'speech':'Odpowiedź'}}}})))])
  with patch.dict(a.os.environ,SUPERVISOR_TOKEN='test'),patch.object(a.websocket,'create_connection',return_value=sock):
   self.assertEqual(a.pipeline('intent','test'),'Odpowiedź')
   self.assertEqual(json.loads(sock.send.call_args.args[0]),dict(id=1,type='assist_pipeline/run',start_stage='intent',end_stage='intent',input=dict(text='test')))
 def test_timeout_once(self):
  a.admin(self.db,dict(op='controlProfile',profile=1,allow=True))
  with patch.object(a,'pipeline',side_effect=TimeoutError) as p:
   self.assertIn('Brak potwierdzenia',self.say('Włącz światło'))
   self.say('Zapamiętaj')
   self.assertEqual(p.call_count,1)

 def turn(self,text,key='start',i=0):
  with patch.object(a,'pipeline',return_value=text) as p:
   result=a.dialogue(self.db,self.h[i],b'pcm',key)
   self.assertLessEqual(p.call_count,1)
   return result
 def test_continuation(self):
  key=self.turn('Dodaj do zakupów chleb')['session']
  self.assertNotIn('session',self.turn('I jeszcze ser',key,1))
  next_key=self.turn('I jeszcze masło',key)['session']
  self.assertNotIn('session',self.turn('I jeszcze mak',key))
  self.assertEqual(self.say('lista zakupów',1),'chleb, masło')
  key=self.turn('Zapisz notatkę: spotkanie',next_key)['session']
  key=self.turn('Dopisz do niej: o piątej',key)['session']
  self.assertIn('spotkanie. o piątej',self.say('moje notatki'))
  self.assertNotIn('spotkanie',self.say('moje notatki',1))
  self.assertNotIn('session',self.turn('Zakończ rozmowę.',key))
  self.assertNotIn('session',self.turn('Dopisz do niej jeszcze',key))
  self.assertIn('Nie mam',self.turn('Dopisz do niej jutro')['answer'])
 def test_expiry(self):
  key=self.turn('Dodaj do zakupów sól')['session']
  with patch.object(a.time,'time',return_value=a.time.time()+151):
   self.assertNotIn('session',self.turn('I jeszcze ser',key))
  self.assertEqual(self.say('lista zakupów'),'sól')
 def test_assist_thread(self):
  a.admin(self.db,dict(op='controlProfile',profile=1,allow=True))
  calls=[]
  def run(stage,data,ctx=None):
   if stage=='stt':return 'A w kuchni?'
   calls.append(ctx.get('assist'))
   ctx['assist']='cid'
   return 'OK'
  with patch.object(a,'pipeline',side_effect=run):
   key=a.dialogue(self.db,self.h[0],b'a','start')['session']
   a.dialogue(self.db,self.h[0],b'b',key)
   a.dialogue(self.db,self.h[0],b'c','start')
  self.assertEqual(calls,[None,'cid',None])
 def test_ws_context(self):
  sock=MagicMock()
  sock.recv.side_effect=map(json.dumps,[dict(type='auth_required'),dict(type='auth_ok'),dict(event=dict(type='run-start',data=dict(conversation_id='new'))),dict(event=dict(type='intent-end',data=dict(intent_output={'response':{'speech':{'plain':{'speech':'OK'}}}})))])
  ctx={'assist':'old'}
  with patch.dict(a.os.environ,SUPERVISOR_TOKEN='test'),patch.object(a.websocket,'create_connection',return_value=sock):
   self.assertEqual(a.pipeline('intent','test',ctx),'OK')
  self.assertEqual(ctx['assist'],'new')
  self.assertEqual(json.loads(sock.send.call_args.args[0])['conversation_id'],'old')
 def test_shops(self):
  key=self.turn('Dodaj mleko do Lidla')['session']
  self.turn('I jeszcze masło',key)
  self.say('Dodaj mleko do Biedronki',1)
  self.say('Dodaj mleko do Lidla',1)
  self.assertEqual(self.say('Co kupić w Lidlu?',1),'mleko, masło')
  self.assertEqual(self.say('Co kupić w Biedronce?'),'mleko')
  self.assertIn('kilku sklepach',self.say('Kupiłam mleko'))
  self.say('Kupiłam mleko w Biedronce',1)
  self.assertEqual(self.say('Co kupić w Biedronce?'),'Lista jest pusta.')
  self.assertEqual(self.say('Co kupić w Lidlu?'),'mleko, masło')
  self.say('Dodaj do zakupów chleb w sklepie Nowy Targ')
  self.assertEqual(self.say('Co kupić w sklepie Nowy Targ?'),'chleb')
  self.say('Dodaj do zakupów chleb')
  self.assertEqual(self.say('Lista zakupów').count('chleb'),2)
 def test_shared_needs(self):
  self.say('Dodaj do zakupów masło i mleko i ser w Lidlu')
  self.say('Kupiłam ser w Lidlu',1)
  self.say('Nie było masła i mleka w Lidlu',1)
  self.assertEqual(self.say('Czego zabrakło?'),'masło (Lidl), mleko (Lidl)')
  self.assertEqual(self.say('Co jeszcze trzeba kupić?'),'masło (Lidl), mleko (Lidl)')
  row=next(x for x in a.execute(self.db,self.h[0],dict(op='memory'))['rows'] if x[2]=='masło')
  self.assertEqual(row[8:10],('missing','B'))
  def mark(i,state,rev):return a.execute(self.db,self.h[i],dict(op='checkShop',id=row[0],state=state,rev=rev))
  self.assertFalse(mark(0,'paused',row[10])['notice'])
  self.assertEqual(self.say('Co jeszcze kupić?',1),'mleko (Lidl)')
  self.assertTrue(mark(1,'bought',row[10])['notice'])
  self.assertFalse(mark(1,'active',row[10]+1)['notice'])
  self.assertIn('masło',self.say('lista zakupów'))
  self.say('Kupiłem masło i mleko')
  self.assertEqual(self.say('Czego zabrakło?',1),'Lista jest pusta.')
  self.assertEqual(self.say('lista zakupów',1),'Lista jest pusta.')
