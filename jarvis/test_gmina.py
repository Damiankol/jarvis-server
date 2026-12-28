import datetime as dt,json,re,sqlite3,unittest,urllib.parse
from pathlib import Path
import finance,gmina,pairing,reminders
PAGE='<meta name="csrf-token" content="tok"><label for="garbageArea">x</label><select id="garbageArea"><option disabled selected>Wybierz obszar</option><option value="70">REJON 1 ALFA</option><option value="71">REJON 2: BETA, GAMMA</option></select>'
NEWS='<li> <a href="%s/9/mgla.html" class="pageOnPageLink">\r\n<div></div><h2 class="pageOnPageHeader">Ostrzeżenie: Gęsta mgła</h2></a></li><li><a href="https://example.org/x" class="pageOnPageLink"><h2 class="pageOnPageHeader">Obcy</h2></a></li>'%gmina.BASE
REPLY=dict(region=dict(name='REJON 2',disposals=[dict(name='Papier',current_date='2026-12-29',next_date='2027-01-22'),dict(name='<b>Szkło</b>',current_date='2026-12-28',next_date=None)]))

class Gmina(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close)
        self.opts={'gmina_rejon':'2'};self.calls=[];self.reply=REPLY;self.down=False
        self.now=dt.datetime(2026,12,28,17,tzinfo=gmina.ZoneInfo('Europe/Warsaw'));self.t=self.now.timestamp()
    def fetch(self,url,form=None):
        self.calls.append((url,form))
        if self.down:raise OSError()
        if form:return json.dumps(self.reply)
        return PAGE if url==gmina.PAGE else NEWS if url==gmina.NEWS else '<p>Komunikat jest ważny od 28-12-2026 12:00:00 do <b>28-12-2026 20:00:00</b></p>'
    def update(self,later=0):gmina.update(self.db,self.opts,self.fetch,lambda:self.t+later)
    def view(self,**kw):return gmina.view(self.db,self.opts,self.now+dt.timedelta(**kw))
    def test_read(self):
        self.update();v=self.view()
        self.assertEqual(self.calls[1][1],dict(region='71',csrf_token='tok',Action='REGION',PluginName='garbage_collection'))
        self.assertEqual([(x['day'],x['title']) for x in v['pickups']],[('2026-12-28','Szkło'),('2026-12-29','Papier'),('2027-01-22','Papier')])
        self.assertEqual(v['warnings'],[dict(title='Gęsta mgła',end='2026-12-28T20:00:00')])
        self.assertFalse(any('example.org' in c[0] for c in self.calls))
        self.assertEqual(self.view(hours=4)['warnings'],[])
        self.assertEqual(len(self.view(days=1)['pickups']),2)
    def test_disabled(self):
        for value in ('brak','',None,'10','0'):
            self.opts={'gmina_rejon':value};self.update();self.assertIsNone(self.view())
        self.assertEqual(self.calls,[]);self.assertEqual(gmina.context(None,'x'),'')
    def test_interval(self):
        self.update();n=len(self.calls);self.update(60);self.assertEqual(len(self.calls),n)
        self.update(1801);self.assertEqual([c[0] for c in self.calls[n:]],[gmina.NEWS])
    def test_failure_keeps_data(self):
        self.update();self.down=True
        with self.assertLogs(level='WARNING'):self.update(6*3600+1)
        self.assertEqual(len(self.view()['pickups']),3);self.assertFalse(self.view()['stale']);self.assertTrue(self.view(hours=49)['stale'])
        self.down=False;n=len(self.calls);self.update(6*3600+1802);self.assertGreater(len(self.calls),n)
    def test_bad_reply(self):
        for self.reply in (dict(region=None),dict(region=dict(disposals=[])),dict(region=dict(disposals=[dict(name='x',current_date='zle')]))):
            self.db.execute('drop table if exists gmina')
            with self.assertLogs(level='WARNING'):self.update()
            self.assertFalse(self.view()['ready'])
    def test_region_change(self):
        self.update();self.opts={'gmina_rejon':'1'};self.assertEqual(self.view()['pickups'],[])
    def test_context(self):
        self.update();s=gmina.context(self.view(),'2026-12-28')
        self.assertIn('2026-12-29 Papier',s);self.assertIn('Gęsta mgła',s)
    def test_reminder(self):
        pairing.setup(self.db);finance.setup(self.db);reminders.setup(self.db)
        self.db.execute("insert into phones values(1,'A',1,'x')");self.update()
        reminders.manage(self.db,dict(op='rule',kind='waste',days=[1],title='',clock='18:00',targets=[1]))
        poll=lambda h:reminders.poll(self.db,1,{'forecast':[]},dt.datetime(2026,12,28,h),self.view()['pickups'])['alerts']
        self.assertEqual(poll(17),[]);a=poll(18)
        self.assertEqual(len(a),1);self.assertEqual(a[0]['heading'],'Odpady · Jutro');self.assertIn('Papier',a[0]['body'])
    def test_image_contains_modules(self):
        here=Path(__file__).parent
        copied=set(re.search('^COPY (.*) \\./$',(here/'Dockerfile').read_text(),re.M).group(1).split())
        self.assertEqual({p.name for p in here.glob('*.py') if not p.name.startswith('test_')}-copied,set())
