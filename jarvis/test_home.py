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
