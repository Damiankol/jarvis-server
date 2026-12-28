import datetime as dt,sqlite3,unittest
from unittest.mock import patch
import home,layout

def panel(**k):return dict(dict(id='pabcd1',kind='panel',column='left',hidden=False,title='A',template='list',hours=24,items=[dict(id='sensor.t')]),**k)
class Layout(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close);layout.samples.clear();home.cache=None;self.addCleanup(setattr,home,'cache',None)
        self.opts=dict(lamp='light.test',temperature='sensor.t')
        self.states=[dict(entity_id='sensor.t',state='21.456',attributes=dict(unit_of_measurement='°C',device_class='temperature')),dict(entity_id='person.a',state='home',attributes=dict(friendly_name='A')),
            dict(entity_id='sensor.text',state='tekst'),dict(entity_id='sensor.big',state='1234567.5',attributes=dict(unit_of_measurement='kWh',device_class='energy')),dict(entity_id='input_text.secret',state='x'),dict(entity_id='sensor.off',state='unavailable')]
    def run_(self,**f):
        with patch.object(home.jarvis,'ha',return_value=self.states):return home.run(self.db,f,self.opts)
    def test_defaults_and_save(self):
        l=layout.load(self.db);self.assertEqual([b['id'] for b in l['blocks']],list(layout.BUILTIN))
        out=self.run_(op='layoutSave',rev=0,blocks=[panel(),dict(id='town',column='right',hidden=True)])
        self.assertEqual(out['rev'],1);self.assertEqual([b['id'] for b in out['blocks']][:2],['pabcd1','town']);self.assertEqual(len(out['blocks']),7)
        self.assertIn('error',self.run_(op='layoutSave',rev=0,blocks=[]))
        self.assertEqual(len(layout.load(self.db)['blocks']),7)
    def test_validation(self):
        bad=[dict(id='x'),dict(column='top'),dict(hidden=1),dict(title='a'*41),dict(template='zle'),dict(hours=5),dict(items=[]),dict(items=[dict(id='sensor.T/../x')]),dict(items=[dict(id='sensor.t')]*2),
            dict(items=[dict(id='sensor.t',low=5,high=1)]),dict(items=[dict(id='sensor.t',low=float('nan'))]),dict(items=[dict(id='sensor.t',digits=True)]),dict(template='chart',items=[dict(id='sensor.a%d'%i) for i in range(7)])]
        for x in bad:
            with self.subTest(x),self.assertRaises((ValueError,KeyError,TypeError)):self.run_(op='layoutSave',rev=0,blocks=[panel(**x)])
        with self.assertRaises(ValueError):self.run_(op='layoutSave',rev=0,blocks=[panel(),panel()])
    def test_values(self):
        items=[dict(id='sensor.t',digits=1,high=20,label='Salon'),dict(id='person.a'),dict(id='sensor.text'),dict(id='sensor.big'),dict(id='sensor.gone'),dict(id='sensor.off',low=5)]
        self.run_(op='layoutSave',rev=0,blocks=[panel(items=items)]);r=self.run_(op='tiles');x=r['panels']['pabcd1']
        self.assertEqual([i['value'] for i in x],['21,5 °C','W domu','tekst','1234567,5 kWh','Brak danych','Brak danych'])
        self.assertEqual((x[0]['label'],x[0]['note'],x[0]['warning']),('Salon','Powyżej 20',True));self.assertFalse(x[5]['warning'])
        self.assertNotIn('person.a',str(r['cards']))
    def test_choices(self):
        ids=lambda op:{x['id'] for x in self.run_(op=op)['choices']}
        self.assertIn('person.a',ids('layoutEdit'));self.assertNotIn('person.a',ids('tilesList'));self.assertNotIn('input_text.secret',ids('layoutEdit'))
    def test_series(self):
        now=dt.datetime.now(dt.timezone.utc);p=lambda h,v:dict(state=v,last_changed=(now-dt.timedelta(hours=h)).isoformat())
        data=[[dict(p(5,'1'),entity_id='sensor.a'),p(3,'unavailable'),p(1,'3')]]
        with patch.object(layout.jarvis,'ha',return_value=data) as api:
            r=layout.series(['sensor.a','sensor.b'],6);layout.series(['sensor.b','sensor.a'],6)
            api.assert_called_once();self.assertIn('&end_time=',api.call_args.args[0]);self.assertNotIn('+00:00',api.call_args.args[0])
        self.assertEqual([v for _,v in r['series']['sensor.a']],[1,3]);self.assertEqual(r['series']['sensor.b'],[])
        for ids,h in (([],6),(['a&b'],6),(['sensor.a'],7)):
            with self.assertRaises(ValueError):layout.valid(ids,h)
