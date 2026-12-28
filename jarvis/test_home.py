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
