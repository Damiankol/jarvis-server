import sqlite3,unittest
from unittest.mock import patch
import home

class Home(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.opts=dict(lamp='light.test',temperature='sensor.t')
        home.cache=None
        self.addCleanup(setattr,home,'cache',None)
    def test_read(self):
        states=[dict(entity_id='sensor.t',state='21.5',attributes={'unit_of_measurement':'°C','secret':'private'}),
                dict(entity_id='binary_sensor.d',state='on',attributes={'device_class':'smoke'}),
                dict(entity_id='person.a',state='home'),
                dict(entity_id='sensor.b',state='15',attributes={'device_class':'battery'})]
        with patch.object(home.jarvis,'ha',return_value=states) as api:
            r=home.run(self.db,dict(op='tiles'),self.opts)
            self.assertEqual(len(r['alerts']),2)
            self.assertNotIn('private',str(r))
            self.assertNotIn('person.a',str(r))
            home.run(self.db,dict(op='tilesSave',pins=['sensor.t','sensor.gone']),self.opts)
            r=home.run(self.db,dict(op='tiles'),self.opts)
            self.assertEqual(len(r['cards']),2)
            self.assertTrue(r['cards'][1]['offline'])
            self.assertEqual(len(r['alerts']),2)
            api.assert_called_once_with('states')
    def test_offline(self):
        with patch.object(home.jarvis,'ha',side_effect=TimeoutError):
            self.assertIn('error',home.run(self.db,dict(op='tiles'),self.opts))
    def test_limit(self):
        with self.assertRaises(ValueError):home.run(self.db,dict(op='tilesSave',pins=['x']*13),self.opts)
    def test_pv(self):
        import datetime as dt
        home.samples.clear()
        instant=dt.datetime.now(dt.timezone.utc).isoformat()
        def ha(path):
            if path=='states':return [dict(entity_id='sensor.pv',state='325',attributes=dict(unit_of_measurement='W',device_class='power'))]
            self.assertIn('filter_entity_id=sensor.pv',path)
            return [[dict(entity_id='sensor.pv',state='325',last_changed=instant)]]
        with patch.object(home.jarvis,'ha',side_effect=ha):
            self.assertFalse(home.run(self.db,dict(op='tiles'),self.opts)['history'])
            home.run(self.db,dict(op='tilesSave',roles={'pv':'sensor.pv'},pins=[]),self.opts)
            out=home.run(self.db,dict(op='tiles'),self.opts)
            self.assertEqual(out['history'][0][1],.325)
            self.assertEqual(out['metrics']['pv']['value'],'325 W')
    def test_lamp_access(self):
        with patch.object(home.jarvis,'action',return_value='OK') as act:
            f=dict(op='lampSet',id=self.opts['lamp'],state='on')
            with self.assertRaises(ValueError):home.run(self.db,f,self.opts)
            opts=dict(self.opts,allow_light=True)
            with self.assertRaises(ValueError):home.run(self.db,dict(f,id='light.other'),opts)
            act.assert_not_called()
            self.assertEqual(home.run(self.db,f,opts)['message'],'OK')
    def test_invalid_sensor(self):
        with self.assertRaises(ValueError):home.run(self.db,dict(op='tilesSave',roles={'pv':'person.test'},pins=[]),self.opts)
    def test_all_domains(self):
        rows=[dict(entity_id='switch.x'+str(i),state='on') for i in range(120)]
        rows.extend([dict(entity_id='input_text.code',state='my-secret'),dict(entity_id='vacuum.k',state='docked',attributes={'friendly_name':'Łazienka','private':'my-secret'}),dict(entity_id='future.abc',state='unknown')])
        with patch.object(home.jarvis,'ha',return_value=rows):
            cards,_=home.read(self.opts)
            self.assertEqual(len(cards),123)
            self.assertNotIn('my-secret',str(cards))
            self.assertEqual(len(home.directory(cards,dict(offset=100,domain='switch'))['rows']),20)
            self.assertIn('W stacji',home.lookup(cards,'lazienka'))
            self.assertIn('Kilka',home.lookup(cards,'switch'))
            self.assertIn('Brak danych',home.lookup(cards,'future.abc'))
            self.assertFalse(any(c['controllable'] for c in cards.values()))
    def test_read_voice(self):
        import io,json
        body={'PATH_INFO':'/voice','REQUEST_METHOD':'POST','CONTENT_LENGTH':'8000','wsgi.input':io.BytesIO(bytes(8000))}
        with patch.object(home.jarvis,'intent',return_value='read:switch.garden'),patch.object(home.jarvis,'ha',return_value=[dict(entity_id='switch.garden',state='on')]) as ha:
            answer=json.loads(home.jarvis.app(body,lambda *a:None,True)[0])
            self.assertIn('Włączone',answer['answer'])
            ha.assert_called_once_with('states')
