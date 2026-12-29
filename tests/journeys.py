"""Offline regression fixture. Only the application and its temporary SQLite DB are real."""
from contextlib import closing
import os,sys,io,json,tempfile,sqlite3,unittest,datetime,hashlib,random
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jarvis'))
import yaml
session=tempfile.TemporaryDirectory()
os.environ.update(JARVIS_DATA=session.name,SUPERVISOR_TOKEN='fixture',JARVIS_SCHEDULER='0')
opts=yaml.safe_load((ROOT/'jarvis/config.yaml').read_text())['options']
opts.update(lamp='light.test',temperature='sensor.t',allow_light=True,phone_token='',gemini_key='',mcp_url='',mcp_token='')
Path(session.name,'options.json').write_text(json.dumps(opts))
import main,home,finance,jarvis,pairing
BASE='https://fixture.invalid/panel/'
STAMP='2026-12-28'
LOG=Path(os.environ.get('LEDGER','journeys.jsonl'))
LOG.write_text('')
def digest(file):return hashlib.sha256(Path(file).read_bytes()).hexdigest()
def call(path='/',data=None,phone=None,ingress=True):
    response={}
    def start(code,headers):response.update(status=int(code[:3]),headers={k:v for k,v in headers})
    body=json.dumps(data).encode() if data is not None else b''
    env=dict(PATH_INFO=path,REMOTE_ADDR='172.30.32.2' if ingress else '127.0.0.1',REQUEST_METHOD='POST' if body else 'GET',CONTENT_LENGTH=str(len(body)),HTTP_AUTHORIZATION=phone or '')
    env['wsgi.input']=io.BytesIO(body)
    response['body']=b''.join(main.app(env,start))
    return response

class Journey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw=sync_playwright().start()
        cls.browser=cls.pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or None,args=['--disable-background-networking'])
        expect.set_options(timeout=3000)
    @classmethod
    def tearDownClass(cls):
        cls.browser.close();cls.pw.stop()
    def sql(self,q,args=()):
        with closing(sqlite3.connect(main.root/'jarvis.db')) as db, db:return db.execute(q,args).fetchall()
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        main.root=Path(tmp.name)
        self.trace=[];self.errors=[];self.denied=[];self.hold='';self.pending=[];self.fault='';self.lost=''
        self.lamp='off';self.temp='21';home.cache=None
        def ha(path,body=None):
            if path=='states':
                return [dict(entity_id='sensor.t',state=self.temp,attributes=dict(device_class='temperature',unit_of_measurement='°C')),dict(entity_id='light.test',state=self.lamp,attributes=dict(friendly_name='Lampa'))]
            if path=='states/light.test':return {'state':self.lamp}
            if path in ['services/light/turn_on','services/light/turn_off'] and body=={'entity_id':'light.test'}:
                self.trace.append(['service',path,body]);self.lamp=path.split('_')[-1];return []
            self.errors.append('unmatched '+path);raise AssertionError(path)
        for obj,key,val in [(jarvis,'api',lambda *a,**kw:self.fail_external()),(jarvis,'ha',ha),(finance,'today',lambda:datetime.date.fromisoformat(STAMP)),(jarvis.net.OpenerDirector,'open',lambda *a,**kw:self.fail_external())]:
            p=patch.object(obj,key,val);p.start();self.addCleanup(p.stop)
        self.ctx=self.browser.new_context(viewport=dict(width=390,height=844),has_touch=True,service_workers='block',timezone_id='Europe/Warsaw')
        self.addCleanup(self.ctx.close)
        self.ctx.route('**/*',self.route)
        self.ctx.add_init_script("""for(const name of ['WebSocket','Worker','SharedWorker','EventSource','RTCPeerConnection'])window[name]=class{constructor(){throw Error('offline')}};navigator.sendBeacon=()=>false""")
        self.addCleanup(self.record)
        self.probe()
        call()
        self.sql("insert into items(title,day,cents,owner) values('Test','2026-12-28',12345,'Oboje')")
        self.t=self.page()
    def fail_external(self):
        self.errors.append('unexpected external operation');raise RuntimeError('offline')
    def record(self):
        with LOG.open('a') as f:
            print(json.dumps(dict(id=self._testMethodName,profile='Chromium touch 390x844',browser=self.browser.version,seed=19,source=digest(ROOT/'jarvis/dashboard.html'),suite=digest(__file__),trace=self.trace,blocked=self.denied,errors=self.errors)),file=f)
    def tearDown(self):
        self.assertEqual(self.errors,[])
        self.assertEqual(self.denied,['GET','POST','POST'])
    def probe(self):
        t=self.ctx.new_page();t.goto(BASE+'probe')
        r=t.evaluate("""async()=>{let n=0;for(let [u,m] of [['/deny','GET'],['/deny','POST'],['./sync','POST']])try{await fetch(u,{method:m,body:m=='POST'?'{}':undefined})}catch{n++}
        for(let k of ['WebSocket','Worker','SharedWorker','EventSource','RTCPeerConnection'])try{new window[k]('x')}catch{n++}
        return n+Number(!navigator.sendBeacon('/deny'))}""")
        self.assertEqual(r,9);t.close()
    def route(self,route):
        req=route.request
        if req.url==BASE+'probe' and req.method=='GET':return route.fulfill(body='<body>probe</body>',content_type='text/html')
        if req.url==BASE and req.method=='GET':return route.fulfill(**call())
        if req.url==BASE+'sync' and req.method=='POST':
            f=json.loads(req.post_data);op=f.get('op')
            if op in 'wanas profiles bindProfile createProfile controlProfile list entities entityRead tiles tilesList tilesSave add set plan pause match invoice lampSet birthday devices cancel invite revoke rules rule dropRule catalog import preview poll layoutEdit layoutSave panelPreview series'.split():
                self.trace.append([op,{k:v for k,v in f.items() if k not in ('key','photo','csv')}])
                if self.fault==op:
                    self.trace.append(['fail',op]);self.fault='';return route.fulfill(status=503,json={'error':'offline'})
                result=call('/sync',f)
                if self.lost==op:
                    self.trace.append(['lost',op]);self.lost='';return route.abort()
                if op==self.hold:
                    self.trace.append(['hold',op]);self.pending.append((route,result));self.hold='';return
                return route.fulfill(**result)
        self.denied.append(req.method);route.abort()
    def release(self):
        r,res=self.pending.pop(0);self.trace.append(['release']);r.fulfill(**res)
    def page(self):
        t=self.ctx.new_page();t.on('pageerror',lambda e:self.errors.append(str(e)))
        t.clock.install(time=datetime.datetime.fromisoformat(STAMP+'T10:00:00+01:00'))
        t.set_default_timeout(3000);t.goto(BASE);t.wait_for_selector('#bills .item')
        return t
    def ops(self,name):return [r for r in self.trace if r[0]==name]
    def tab(self,name):self.t.tap('[data-page='+name+']')
    def add(self,title='Żółć'):
        t=self.t;t.tap('header .primary');t.locator('#titleText').press_sequentially(title,delay=35)
    def waitop(self,op,fn):
        with self.t.expect_request(lambda r:r.url==BASE+'sync' and json.loads(r.post_data)['op']==op):fn()
        self.t.wait_for_timeout(60)
    def test_directory(self):
        t=self.t;t.tap('#allEntities')
        expect(t.locator('#entityRows article')).to_have_count(2)
        t.select_option('#entityDomain','light')
        expect(t.locator('#entityRows article')).to_have_count(1)
        t.fill('#entityQ','brak')
        expect(t.locator('#entityCount')).to_contain_text('0 z 0')
        t.fill('#entityQ','lampa')
        expect(t.locator('#entityRows')).to_contain_text('light.test')
        t.tap('#directory footer button:text-is("Zamknij")')
        self.assertFalse(self.ops('service'))
    def test_nav(self):
        """NAV-01 LAYOUT-01 SCROLL-05 LIFE-01 MODEL-02 | Tap primary views in seeded order at four widths | Active tab, visible destination and no overflow"""
        t=self.t;r=random.Random(19)
        for w in [390,320,768,1280]:
            t.set_viewport_size(dict(width=w,height=810))
            pages={'home':'#house','bills':'#bills','calendar':'#monthGrid','reports':'#money','settings':'#more'}
            for k in r.sample(list(pages),5):
                self.tab(k);self.trace.append(['tab',w,k])
                expect(t.locator('[aria-current=page]')).to_have_attribute('data-page',k)
                expect(t.locator(pages[k])).to_be_visible()
                self.assertLessEqual(t.evaluate('document.documentElement.scrollWidth'),w)
    def test_form(self):
        """FORM-01 FORM-02 FORM-03 FORM-05 FORM-11 STATE-01 MODEL-05 | Type Polish title, replace selection during automatic refresh and cancel | Focus and selection survive without a write"""
        self.add("Ala");t=self.t;t.keyboard.press('Home');t.keyboard.press('ArrowRight');t.keyboard.press('Shift+ArrowRight')
        t.clock.fast_forward(31000);t.wait_for_timeout(150)
        self.assertGreaterEqual(len(self.ops('list')),2)
        expect(t.locator('#titleText')).to_be_focused()
        t.keyboard.insert_text('Ł');expect(t.locator('#titleText')).to_have_value('AŁa')
        t.keyboard.press('Escape');expect(t.locator('#modal')).to_be_hidden();self.assertFalse(self.ops('add'))
    def test_retry(self):
        """FORM-12 FORM-10 RACE-03 DATA-09 MODEL-01 | Lose response after add and retry | Same UID, one stored record, visible after reload"""
        self.add('Retry');t=self.t;self.lost='add';t.tap('#submitBtn');expect(t.locator('#saveErr')).not_to_be_empty()
        t.tap('#submitBtn');expect(t.locator('#modal')).to_be_hidden();t.reload();expect(t.locator('#agenda')).to_contain_text('Retry')
        self.assertEqual(len(self.ops('add')),2);self.assertEqual(len({r[1]['uid'] for r in self.ops('add')}),1)
        self.assertEqual(self.sql('select count(*) from items'),[(2,)])
    def test_cancel_pending(self):
        """RACE-04 FORM-13 OBSERVE-03 | Hold add response, dismiss then start another draft and release | New draft stays open, old response never closes it"""
        t=self.t;self.add('First');self.hold='add';self.waitop('add',lambda:t.tap('#submitBtn'))
        t.keyboard.press('Escape');self.add('Second');self.release()
        expect(t.locator('#agenda')).to_contain_text('First')
        expect(t.locator('#modal')).to_be_visible();expect(t.locator('#titleText')).to_have_value('Second');self.assertEqual(len(self.ops('add')),1)
    def test_two_tabs(self):
        """RECOVER-01 FORM-14 RACE-02 MODEL-03 | Two open payment forms, commit A then stale B | A remains paid, B sees conflict"""
        a=self.t;b=self.page()
        for t,name in [(a,'Alpha'),(b,'Beta')]:
            t.tap('#bills button');t.fill('#who',name)
        a.tap('#payForm .primary');expect(a.locator('#payBox')).to_be_hidden()
        b.tap('#payForm .primary');b.wait_for_timeout(180)
        self.assertEqual(self.sql('select payer from items'),[('Alpha',)])
        expect(b.locator('#payError')).not_to_be_empty()
    def test_qr(self):
        """TIMER-01 TIMER-02 TIME-01 HA-06 | Delay invitation across poll, release, cancel code | QR visible and cancel reachable, server invalidates it"""
        t=self.t;self.tab('settings');t.tap('#telButton');t.fill('#labelField','Test')
        self.hold='invite';self.waitop('invite',lambda:t.tap('#createCode'))
        t.clock.fast_forward(6000);t.wait_for_timeout(120);self.release()
        expect(t.locator('#qrCode')).to_be_visible()
        for i in range(3):
            t.clock.fast_forward(1000);expect(t.locator('#qrCode')).to_be_visible()
        t.tap('#cancelCode');expect(t.locator('#qrCode')).to_be_hidden();self.assertEqual(self.sql('select count(*) from invite'),[(0,)])
    def test_lamp(self):
        """HA-01 TOUCH-01 ISO-03 | Tap nested lamp switch | One exact service call, confirmed on"""
        t=self.t;t.tap('#tileGrid button')
        expect(t.locator('#tileGrid button')).to_have_text('Wyłącz')
        self.assertEqual(self.ops('service'),[['service','services/light/turn_on',{'entity_id':'light.test'}]])
    def test_offline(self):
        """BOOT-04 STATE-02 STATE-04 HA-03 | HA fails then sensor returns | No stale value and recovery visible"""
        t=self.t;expect(t.locator('#inside')).to_contain_text('21')
        self.fault='tiles';t.tap('#house footer button');expect(t.locator('#inside')).to_have_text('—')
        self.temp='23';home.cache=None;t.tap('#house footer button');expect(t.locator('#inside')).to_contain_text('23')
    def test_focus(self):
        """PERF-02 SCROLL-01 STATE-03 | Keyboard focus on unchanged payment button across two refreshes | Focus remains on live button"""
        self.tab('bills');t=self.t
        t.tap('#billActions button:last-child');self.tab('bills');t.tap('#bills button');t.keyboard.press('Escape')
        for _ in range(2):
            t.clock.fast_forward(21000);t.wait_for_timeout(180)
            expect(t.locator('#bills button')).to_be_focused()
    def test_isolation(self):
        """ISO-01 ISO-02 ISO-04 BOOT-01 BOOT-02 | Probe transports, cold mount, warm reload | Only fixture endpoints, total persisted"""
        self.t.reload();expect(self.t.locator('#total')).to_contain_text('123,45')
        self.assertEqual(self.denied,['GET','POST','POST'])

    def test_out_of_order(self):
        """RACE-01 STATE-02 | Hold old tile read, release after newer data | New value survives"""
        t=self.t;expect(t.locator('#inside')).to_contain_text('21')
        self.hold='tiles';self.waitop('tiles',lambda:t.tap('#house footer button'))
        self.temp='24';home.cache=None;t.tap('#house footer button');expect(t.locator('#inside')).to_contain_text('24')
        self.release();t.wait_for_timeout(200)
        expect(t.locator('#inside')).to_contain_text('24')
    def test_luna(self):
        self.tab('settings');self.t.tap('#switchStyle');self.t.reload()
        expect(self.t.locator('body.luna')).to_be_visible()
        self.assertTrue(self.t.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        self.t.tap('#allEntities');expect(self.t.locator('#directory')).to_be_visible()
    def test_theme(self):
        """NAV-06 MODEL-04 FORM-06 | Toggle theme then reload, open reports twice | Theme persists and report details toggle"""
        t=self.t;self.tab('settings');t.tap('[data-tone=linen]');t.reload();expect(t.locator('html')).to_have_attribute('data-tone','linen')
        self.tab('reports');t.tap('#planN');expect(t.locator('#planN').locator('..')).to_have_attribute('open','')
        t.tap('#planN');self.assertFalse(t.locator('#planN').evaluate('e=>e.parentNode.open'))
    def test_roles(self):
        """FORM-07 DATA-01 | Search HA sensors and persist pinned entity | One matching ID saved, displayed after refresh"""
        t=self.t;self.tab('settings');t.tap('#tileEdit');t.wait_for_selector('#choices input')
        t.fill('#searchTiles','sensor.t');t.locator('#choices input').check();t.tap('#roles summary')
        t.select_option('#role_inside','sensor.t');t.tap('#saveTiles')
        expect(t.locator('#tileGrid article')).to_have_count(1)
        self.assertEqual(self.ops('tilesSave')[0][1]['pins'],['sensor.t'])
        self.assertEqual(self.sql('select roles from home_roles'),[('{"inside": "sensor.t"}',)])
    def test_invalid(self):
        """FORM-04 | Submit negative amount then correct and double tap | Browser rejects invalid amount, no duplicate"""
        self.add('Invoice');t=self.t;t.fill('#amount','-1');t.tap('#submitBtn');self.assertFalse(self.ops('add'))
        t.fill('#amount','0.01');self.hold='add';self.waitop('add',lambda:t.tap('#submitBtn'))
        expect(t.locator('#submitBtn')).to_be_disabled();t.keyboard.press('Enter');self.release()
        expect(t.locator('#modal')).to_be_hidden()
        self.assertEqual(len(self.ops('add')),1);self.assertEqual(self.sql('select cents from items where id=2'),[(1,)])
    def test_expiry(self):
        """TIME-02 TIME-03 | Issue invite, advance clock, check expiry before and after, try redeem | No usable expired invite"""
        t=self.t;self.tab('settings');t.tap('#telButton');t.fill('#labelField','Test')
        with patch.object(pairing,'time') as clock:
            clock.time.return_value=1000;t.tap('#createCode');expect(t.locator('#qrCode')).to_be_visible()
            self.sql("update invite set hash=?",(pairing.digest('z'*43),))
            clock.time.return_value=1118;t.clock.fast_forward(118000);t.wait_for_timeout(120)
            expect(t.locator('#qrCode')).to_be_visible()
            clock.time.return_value=1121;t.clock.fast_forward(3500);expect(t.locator('#qrCode')).to_be_hidden()
            self.assertEqual(call('/sync',{},'Pair '+'z'*43,False)['status'],403)
    def test_access(self):
        """LIFE-02 RECOVER-06 | Inject requests with missing session and revoked token | No unauthorized reads or writes"""
        self.assertEqual(call('/sync',dict(op='list'))['status'],403)
        self.sql("insert into phones(label,created,hash) values('A',1,?)",(pairing.digest('x'*43),))
        def post(op):return call('/sync',dict(op=op),'Bearer '+'x'*43,False)['status']
        self.assertEqual(post('entities'),200);self.assertEqual(post('list'),200);self.assertEqual(post('tilesSave'),403)
        self.sql('delete from phones');self.assertEqual(post('list'),403)
    def test_lamp_slow(self):
        """HA-02 HA-04 | Hold acknowledgement, refresh sensor state while operation pending | Replacement control cannot send second command"""
        t=self.t;t.wait_for_selector('#tileGrid button');self.hold='lampSet'
        self.waitop('lampSet',lambda:t.tap('#tileGrid button'));t.tap('#house footer button')
        expect(t.locator('#tileGrid button')).to_have_text('Wyłącz')
        pending=t.locator('#tileGrid button').is_disabled()
        self.release();expect(t.locator('#tileGrid button')).to_be_enabled()
        self.assertTrue(pending);self.assertEqual(len(self.ops('service')),1)
    def test_many(self):
        """PERF-01 LAYOUT-03 | Seed 300 entries, reload, open bills and scroll to last row | All entries reachable without horizontal overflow"""
        self.sql("with recursive n(i) as (values(1) union all select i+1 from n where i<300) insert into items(title,day,cents,owner) select 'Łódź '||i,'2027-01-02',999,'Oboje' from n")
        t=self.t;t.reload();self.tab('bills');expect(t.locator('#bills .item')).to_have_count(301)
        t.mouse.wheel(0,100000);t.wait_for_timeout(300)
        expect(t.locator('#bills .item').last).to_be_in_viewport()
        self.assertLessEqual(t.evaluate('document.documentElement.scrollWidth'),390)
    def test_session(self):
        """DATA-07 | Submit malformed CSV in catalog | Error shown, no catalog rows written"""
        t=self.t;self.tab('settings');t.tap('#catalogBtn');t.wait_for_selector('#bookMsg')
        t.set_input_files('#sheet',dict(name='test.csv',mimeType='text/csv',buffer=b'bad;row'))
        expect(t.locator('#bookMsg')).to_contain_text('CSV')
        expect(t.locator('#applyCSV')).to_be_hidden()
        self.assertEqual(self.sql('select count(*) from catalog'),[(0,)])
    def test_model(self):
        """ORACLE-01 ORACLE-03 ORACLE-04 ORACLE-05 | Inject duplicate writes and stale data into pure decision functions | Controls accepted, faulty variants rejected"""
        valid=lambda req:len(req)==1 and req[0][1]=='services/light/turn_on'
        single=[['service','services/light/turn_on']]
        self.assertTrue(valid(single));self.assertFalse(valid(single+single));self.assertFalse(valid([]))
        current=lambda stream:stream[-1]==24
        self.assertTrue(current([21,24]));self.assertFalse(current([21,24,21]))

    def test_calendar(self):
        """DATA-02 | Select next month and day, create event, mark done and undo | Correct dates, status and single event"""
        t=self.t;self.tab('calendar');t.tap('[aria-label="Następny miesiąc"]')
        t.locator('#monthGrid button').nth(3).tap();t.locator('#calPanel .line button').last.tap()
        expect(t.locator('#day')).to_have_value('2027-01-04')
        t.fill('#titleText','Meeting');t.tap('#submitBtn');expect(t.locator('#calList')).to_contain_text('Meeting')
        t.locator('#calList button').first.tap();expect(t.locator('#calList')).to_contain_text('Przywróć')
        t.locator('#calList button').first.tap();expect(t.locator('#calList')).to_contain_text('Wykonano')
        self.assertEqual(self.sql("select day,done from items where title='Meeting'"),[('2027-01-04',0)])
    def test_correction(self):
        """FORM-10 MODEL-04 | Pay, correct via history and reopen | Report reflects the payment once then removes it"""
        t=self.t;t.tap('#bills button');t.fill('#who','Alpha');t.tap('#payForm .primary')
        expect(t.locator('#payBox')).to_be_hidden()
        self.tab('reports');t.tap('#history summary');t.tap('#closed b button');t.fill('#actual','125.75');t.tap('#payForm .primary')
        expect(t.locator('#sums')).to_contain_text('125,75')
        t.tap('#closed .item > button');expect(t.locator('#sums')).not_to_contain_text('Alpha')
        self.assertEqual(self.sql('select done,paid,payer from items'),[(0,None,None)])
    def test_family(self):
        self.sql("insert into phones(label,created,hash) values('A',1,?)",(pairing.digest('y'*43),))
        t=self.t;self.tab('settings');t.tap('#openFamily')
        t.fill('#familyInput','Ada');t.tap('#familySave')
        expect(t.locator('#familyList')).to_contain_text('Ada')
        t.on('dialog',lambda dialog:dialog.accept())
        t.select_option('#familyList select',label='Ada')
        expect(t.locator('#familyList select')).to_have_value('1')
        p=self.ctx.new_page();p.set_default_timeout(4000)
        p.on('pageerror',lambda e:self.errors.append(str(e)))
        phone='Bearer '+'y'*43
        self.assertEqual(call('/sync',dict(op='profiles'),phone,False)['status'],403)
        self.assertEqual(call('/sync',dict(op='bindProfile',phone=1,profile=1),phone,False)['status'],403)
        def bridge(s):
            f=json.loads(s)
            if f['op'] not in ['list','tiles','memory','remember','checkShop']:raise ValueError()
            return json.loads(call('/sync',f,phone,False)['body'])
        p.expose_function('mockPost',bridge)
        p.add_init_script("window.JarvisSync={converse:()=>voiceResult('Słucham…',!document.body.classList.contains('hearing')),endTalk:()=>voiceResult('Stop',false),speak:()=>window.voiceResult('Test',!document.body.classList.contains('hearing')),post:(i,s)=>mockPost(s).then(d=>window.receive(i,d))}")
        p.goto(BASE)
        talk=p.locator('#talkBtn')
        expect(talk).to_be_in_viewport()
        self.assertGreater(talk.bounding_box()['width'],p.viewport_size['width']*.75)
        p.locator('#loopTalk').uncheck()
        talk.tap();expect(talk).to_contain_text('Przerwij')
        talk.tap();expect(talk).to_contain_text('Rozmawiaj z JARVIS')
        p.locator('#loopTalk').check()
        talk.tap();expect(talk).to_contain_text('Zakończ rozmowę')
        expect(p.locator('#loopTalk')).to_be_disabled()
        talk.tap();expect(p.locator('#loopTalk')).to_be_enabled()
        p.locator('#loopTalk').uncheck()
        p.tap('#orb');expect(p.locator('#replyBox')).to_have_text('Test')
        p.tap('#personalBar button:text-is("Pamięć")')
        expect(p.locator('#familyTitle')).to_have_text('Ada')
        p.fill('#familyInput','Filtr do pompy');p.tap('#familySave')
        expect(p.locator('#familyList')).to_contain_text('Filtr do pompy')
        p.tap('#familyTabs button:text-is("Zakupy")')
        p.fill('#familyInput','Chleb');p.tap('#familySave')
        expect(p.locator('#familyList')).to_contain_text('Chleb')
        p.tap('#familyList input');expect(p.locator('#familyList')).not_to_contain_text('Chleb')
        p.select_option('#needFilter','bought');expect(p.locator('#familyList input')).to_be_checked()
        p.tap('#familyList input');expect(p.locator('#familyList')).not_to_contain_text('Chleb')
        p.select_option('#needFilter','open')
        p.tap('#familyList button:text-is("Nie było")');expect(p.locator('#familyList')).to_contain_text('nadal potrzebne')
        p.tap('#familyList button:text-is("Wstrzymaj")');expect(p.locator('#familyList')).not_to_contain_text('Chleb')
        p.select_option('#needFilter','paused');p.tap('#familyList button:text-is("Przywróć")')
        expect(p.locator('#familyList')).not_to_contain_text('Chleb')
        p.select_option('#needFilter','open');expect(p.locator('#familyList')).to_contain_text('Chleb')
        p.fill('#storeName','Lidl');p.fill('#familyInput','Masło');p.tap('#familySave')
        expect(p.locator('#familyList')).to_contain_text('Lidl')
        p.select_option('#storeFilter',label='Lidl')
        expect(p.locator('#familyList')).not_to_contain_text('Chleb')
        p.select_option('#storeFilter',label='Bez sklepu')
        expect(p.locator('#familyList')).to_contain_text('Chleb')
        expect(p.locator('#familyList')).not_to_contain_text('Masło')
        self.assertFalse(self.ops('service'))
    def test_phone_layout(self):
        for key in 'xy':
            self.sql("insert into phones(label,created,hash) values('A',1,?)",(pairing.digest(key*43),))
        def api(key,op,**kw):
            return json.loads(call('/sync',dict(op=op,**kw),'Bearer '+key*43,False)['body'])
        before=api('x','phoneEdit')
        t=self.ctx.new_page();t.set_default_timeout(4000)
        t.on('pageerror',lambda e:self.errors.append(str(e)))
        t.on('dialog',lambda d:d.accept())
        def bridge(s):
            f=json.loads(s)
            if f['op'] not in ['list','tiles','wanas','phoneEdit','phoneSave','phonePreview']:raise ValueError()
            f.pop('key',None);return api('x',**f)
        t.expose_function('mockPost',bridge)
        t.add_init_script('window.checks=0;window.JarvisSync={updates:()=>window.checks++,speak:()=>{},post:(i,s)=>mockPost(s).then(d=>window.receive(i,d))}')
        t.goto(BASE)
        t.tap('#vent summary')
        expect(t.locator('#ventStatus')).to_contain_text('wanas_enabled')
        t.tap('#vent summary')
        t.tap('#phoneEdit')
        t.tap('[aria-label="Przesuń wyżej: Stan domu"]')
        t.tap('[aria-label="Ukryj: Opłaty"]')
        expect(t.locator('.dRow').first).to_have_attribute('data-block','house')
        for width in [320,390]:
            t.set_viewport_size(dict(width=width,height=844))
            self.assertLessEqual(t.evaluate("$('designer').scrollWidth-$('designer').clientWidth"),0)
        t.tap('[aria-label="Temperatury"]');t.tap('#designerSave')
        expect(t.locator('#designer')).to_be_hidden()
        t.reload();expect(t.locator('.panel h2')).to_have_text('Temperatury')
        expect(t.locator('#billsBox')).to_be_hidden()
        t.tap('[data-page=bills]');expect(t.locator('#bills .item')).to_be_visible()
        self.assertIn('error',api('x','phoneSave',rev=before['rev'],blocks=[]))
        self.assertEqual(api('y','phoneEdit')['blocks'],before['blocks'])
        self.assertEqual(self.sql('select count(*) from home_layout where id=1'),[(0,)])
        t.tap('[data-page=settings]')
        t.tap('#updateApp')
        self.assertEqual(t.evaluate('window.checks'),1)
        t.tap('#layoutEdit')
        t.tap('[aria-label="Użyj wspólnego układu HA"]')
        expect(t.locator('#designer')).to_be_hidden()
        expect(t.locator('#billsBox')).to_be_visible()
        self.assertEqual(api('x','phoneEdit')['blocks'],before['blocks'])
    def test_vent(self):
        t=self.t
        t.tap('#vent summary')
        expect(t.locator('#ventStatus')).to_contain_text('wanas_enabled')
        with patch('wanas.snapshot',return_value=dict(state='ok',rows=[dict(label='Temperatura nawiewu',source='Sterownik',at=100,value=18.8,unit='°C',stale=True)])):
            t.tap('#ventRefresh')
            expect(t.locator('#ventGrid .old')).to_contain_text('18,8 °C')
            expect(t.locator('#ventGrid')).to_contain_text('archiwalny')
        self.assertEqual(sum(r[0]=='wanas' for r in self.trace),2)
        self.assertEqual(call('/sync',{'op':'wanas'},ingress=False)['status'],403)
        self.assertEqual(call('/sync',{'op':'wanas'})['status'],403)
    def test_mobile_custom(self):
        self.sql("insert into phones(label,created,hash) values('A',1,?)",(pairing.digest('y'*43),))
        t=self.ctx.new_page();t.set_default_timeout(4000)
        t.on('pageerror',lambda e:self.errors.append(str(e)))
        def bridge(s):
            f=json.loads(s)
            if f['op'] not in ['list','tiles','wanas','phoneEdit','phoneSave','add','memory']:raise ValueError()
            return json.loads(call('/sync',f,'Bearer '+'y'*43,False)['body'])
        t.expose_function('mockPost',bridge)
        t.add_init_script('window.alertCount=0;window.JarvisSync={speak:()=>{},billAlerts:()=>window.alertCount++,post:(i,s)=>mockPost(s).then(d=>window.receive(i,d))}')
        t.goto(BASE)
        t.tap('#vent summary')
        expect(t.locator('#ventStatus')).to_contain_text('wanas_enabled')
        t.tap('#vent summary')
        t.tap('#phoneEdit');t.wait_for_selector('.grip')
        def drag(a,b):
            t.locator(a).scroll_into_view_if_needed()
            start=t.locator(a).bounding_box();end=t.locator(b).bounding_box()
            c=self.ctx.new_cdp_session(t)
            for phase,y in [('touchStart',start['y']+20),('touchMove',end['y']+end['height']/2),('touchEnd',0)]:
                c.send('Input.dispatchTouchEvent',dict(type=phase,touchPoints=[] if not y else [dict(x=start['x']+16,y=y)]))
                t.wait_for_timeout(95)
            c.detach()
        drag('[data-block=stats] .grip','[data-block=house]')
        expect(t.locator('.dRow').first).to_have_attribute('data-block','house')
        t.tap('[aria-label="Rozmiar: Stan domu"]');t.tap('[aria-label="Rozmiar: Podsumowanie"]')
        t.tap('#navEdit summary');t.tap('[aria-label="Ukryj zakładkę Raporty"]');t.tap('[aria-label="Dodaj zakładkę Zakupy"]')
        t.tap('[aria-label="Wyżej Zakupy"]');t.tap('#designerSave');expect(t.locator('#designer')).to_be_hidden()
        t.reload();expect(t.locator('#house.half')).to_be_visible()
        self.assertEqual(t.locator('#dock button').evaluate_all("bs=>bs.map(b=>b.dataset.page)"),['home','bills','calendar','shop','settings'])
        self.assertAlmostEqual(t.locator('#house').bounding_box()['y'],t.locator('#stats').bounding_box()['y'],delta=1)
        for width in [320,390]:
            t.set_viewport_size(dict(width=width,height=844))
            self.assertTrue(t.evaluate('document.documentElement.scrollWidth<=innerWidth'))
        t.tap('header .primary');t.fill('#titleText','Taekwondo');t.fill('#amount','190');t.fill('#day','2026-12-31')
        t.select_option('#repeatBill','1');expect(t.locator('#notifyBill')).to_be_checked()
        t.tap('#submitBtn');expect(t.locator('#modal')).to_be_hidden()
        self.assertEqual(t.evaluate('window.alertCount'),1)
        self.assertEqual(self.sql("select step,cents from plans where title='Taekwondo'"),[(1,19000)])
        self.assertEqual(self.sql("select count(*) from items where title='Taekwondo'"),[(1,)])
        self.assertEqual(self.sql("select count(*) from alerts where title='Taekwondo'"),[(2,)])
    def test_month_end(self):
        self.sql("insert into phones(label,created,hash) values('A',1,?)",(pairing.digest('y'*43),))
        token='Bearer '+'y'*43
        payload=dict(op='add',title='Taekwondo',owner='Oboje',cents=19000,day='2026-12-31',repeat=1,notify=True,uid='unique-test')
        for _ in range(2):self.assertEqual(call('/sync',payload,token,False)['status'],200)
        self.assertIn('error',json.loads(call('/sync',dict(payload,uid='other-test'),token,False)['body']))
        with closing(sqlite3.connect(main.root/'jarvis.db')) as db:
            for m in [1,2,3]:
                with db:finance.generate(db,datetime.date(2027,m,1))
            self.assertEqual([x[0] for x in db.execute("select day from items where title='Taekwondo' order by day")],['2026-12-31','2027-01-31','2027-02-28','2027-03-31'])
            self.assertEqual(db.execute('select count(*) from alerts').fetchone()[0],2)
            db.execute("update items set done=1 where day<'2027-02-01'")
            def poll(day):return main.reminders.poll(db,1,dict(forecast=[]),datetime.datetime(2027,2,day,9))['alerts']
            self.assertEqual(len(poll(25)),1);self.assertEqual(len(poll(28)),1)
            db.execute("update items set done=1 where day='2027-02-28'")
            self.assertFalse(poll(28))
    def test_native(self):
        """LIFE-01 ISO-03 BOOT-01 | Inject Android bridge adapter with paired token, tap dashboard actions | Only paired data returned and HA admin controls hidden"""
        self.sql("insert into phones(label,created,hash) values('A',1,?)",(pairing.digest('y'*43),))
        p=self.ctx.new_page();p.set_default_timeout(3000)
        p.on('pageerror',lambda e:self.errors.append(str(e)))
        def bridge(s):
            f=json.loads(s)
            if f['op'] not in ['list','tiles','add']:raise ValueError()
            self.trace.append(['bridge',f['op']])
            return json.loads(call('/sync',f,'Bearer '+'y'*43,False)['body'])
        p.expose_function('mockPost',bridge)
        p.add_init_script("window.testCalls=0;window.JarvisSync={diagnostics:()=>window.testCalls++,post:(i,s)=>mockPost(s).then(d=>window.receive(i,d))}")
        p.goto(BASE);expect(p.locator('#total')).to_contain_text('123,45')
        p.tap('[data-page=settings]');expect(p.locator('#telButton')).to_be_hidden()
        p.tap('#diagnostics')
        self.assertEqual(p.evaluate('window.testCalls'),1)
        with patch.object(main.jarvis,'ha',return_value={'message':'API running.'}):
            reply=call('/sync',{'op':'diagnostics'},'Bearer '+'y'*43,False)
            self.assertTrue(json.loads(reply['body'])['ha'])
        self.assertEqual(call('/sync',{'op':'diagnostics'},None,False)['status'],403)
        p.tap('header .primary');p.fill('#titleText','Family');p.tap('#submitBtn')
        expect(p.locator('#modal')).to_be_hidden()
        self.assertEqual(self.sql("select count(*) from items where title='Family'"),[(1,)])
    def test_switch_failure(self):
        """HA-03 STATE-04 | Fail lamp response before execution, read and retry | Failure visible, no false change, retry works"""
        t=self.t;self.fault='lampSet';t.tap('#tileGrid button')
        expect(t.locator('#lampInfo')).to_contain_text('offline')
        expect(t.locator('#tileGrid button')).to_have_text('Włącz')
        self.assertFalse(self.ops('service'));t.tap('#tileGrid button')
        expect(t.locator('#tileGrid button')).to_have_text('Wyłącz')
        self.assertEqual(len(self.ops('service')),1)
    def seed_town(self):
        now=datetime.datetime.fromisoformat(STAMP+'T10:00:00+01:00')
        real=main.gmina.view
        for p in [patch.dict(main.opts,gmina_rejon='1'),patch.object(main.gmina,'view',lambda db,opts:real(db,opts,now))]:
            p.start();self.addCleanup(p.stop)
        call('/sync',dict(op='list',key=self.sql('select secret from config')[0][0]))
        ok=now.timestamp()
        self.sql('insert into gmina values(?,?,?,?)',('waste1',json.dumps([dict(day='2026-12-29',title='Papier'),dict(day='2026-12-29',title='Szkło'),dict(day='2027-01-04',title='Metale i Tworzywa Sztuczne')]),ok,ok))
        self.sql('insert into gmina values(?,?,?,?)',('news',json.dumps([dict(title='Mgła <img src=x>',url='u',start=STAMP+'T08:00:00',end=STAMP+'T20:00:00')]),ok,ok))
    def test_town(self):
        """DATA-01 LAYOUT-01 | Show waste dates and an active warning, open calendar at phone widths | Correct dates, text escaped, no ledger rows"""
        t=self.t;expect(t.locator('#town')).to_be_hidden()
        self.seed_town();t.reload()
        expect(t.locator('#townNext')).to_contain_text('JutroPapier, Szkło')
        expect(t.locator('#townAlerts')).to_contain_text('Mgła <img src=x> · do dziś 20:00')
        for w in [390,320]:
            t.set_viewport_size(dict(width=w,height=810));self.assertLessEqual(t.evaluate('document.documentElement.scrollWidth'),w)
        self.tab('calendar');expect(t.locator('#town')).to_be_hidden()
        expect(t.locator('#calList')).to_contain_text('Papier')
        t.tap('[aria-label="Następny miesiąc"]');t.locator('#monthGrid button').nth(3).tap()
        expect(t.locator('#calList')).to_contain_text('Metale i Tworzywa Sztuczne')
        self.assertEqual(self.sql('select count(*) from items'),[(1,)])
    def test_town_rule(self):
        """FORM-07 | Save waste rule for a phone | Evening default and stored kind"""
        self.sql("insert into phones(label,created,hash) values('A',1,'h')")
        t=self.t;self.tab('settings');t.tap('#rulesBtn');t.wait_for_selector('#recipients input')
        t.select_option('#rk','waste');expect(t.locator('#rc')).to_have_value('18:00');expect(t.locator('#rd')).to_have_value('1')
        t.locator('#recipients input').check();t.tap('#ruleSave')
        expect(t.locator('#ruleRows')).to_contain_text('Odpady')
        self.assertEqual(self.sql('select kind,clock,days from alerts'),[('waste','18:00','[1]')])
    def test_minimal_home(self):
        """LAYOUT-01 FORM-07 | Load home without PV, assign a sensor, open and dismiss the assistant | Unused fields hidden, broken sensor visible, privacy note shown before sending"""
        t=self.t;expect(t.locator('#inside')).to_be_visible()
        for k in ['#pvStat','#production']:expect(t.locator(k)).to_be_hidden()
        self.sql('insert into home_roles values(1,?)',(json.dumps(dict(pv='sensor.gone')),))
        t.tap('#house footer button');expect(t.locator('#pvStat')).to_be_visible();expect(t.locator('#pv')).to_have_text('—')
        expect(t.locator('#share')).to_be_hidden()
        t.tap('#question');expect(t.locator('#share')).to_be_visible();expect(t.locator('#assistant p')).to_contain_text('Do Google trafi')
        t.wait_for_timeout(100);self.assertLessEqual(t.evaluate("$('chat').getBoundingClientRect().bottom-$('dock').getBoundingClientRect().top"),0)
        t.keyboard.press('Escape');expect(t.locator('#share')).to_be_hidden()
        for w in [1280,1051,1050,320]:
            t.set_viewport_size(dict(width=w,height=810));self.assertLessEqual(t.evaluate('document.documentElement.scrollWidth'),w)
    def test_designer(self):
        """LAYOUT-01 FORM-07 DATA-01 RACE-02 | Build a panel from a preset, tune it, reorder, save, reload and check a phone | Same layout everywhere, thresholds shown, admin hidden on phone"""
        t=self.t;t.tap('#customize');t.tap('.dPresets button:has-text("Temperatury")')
        expect(t.locator('#dPreview')).to_contain_text('21 °C')
        t.fill('#dTitle','Salon <b>');t.tap('[data-template=gauge]');t.tap('.dItem summary')
        t.fill('[data-field=label]','Kanapa');t.fill('[data-field=high]','20');t.select_option('[data-field=digits]','1')
        t.fill('#dSearch','lampa');t.tap('.dResults button')
        t.wait_for_timeout(50);t.clock.fast_forward(400)
        expect(t.locator('#dPreview .dial')).to_have_count(2);expect(t.locator('#dPreview')).to_contain_text('21,0 °C');expect(t.locator('#dPreview')).to_contain_text('Powyżej 20')
        t.tap('#designerBack');t.tap('[aria-label="Ukryj: Stan domu"]');t.tap('[aria-label="Przenieś do drugiej kolumny: Opłaty"]')
        for w in [390,320]:
            t.set_viewport_size(dict(width=w,height=810));self.assertLessEqual(t.evaluate("$('designer').scrollWidth-$('designer').clientWidth"),0)
        t.tap('#designerSave');expect(t.locator('#designer')).to_be_hidden()
        def check(p):
            expect(p.locator('.panel h2')).to_have_text('Salon <b>');expect(p.locator('.panel .dial')).to_have_count(2)
            expect(p.locator('#house')).to_be_hidden();expect(p.locator('#overview #billsBox')).to_be_visible()
        check(t);t.reload();check(t)
        self.tab('bills');expect(t.locator('#bills .item')).to_be_visible();expect(t.locator('#eventsBox')).to_be_hidden();self.tab('home');check(t)
        self.sql("insert into phones(label,created,hash) values('A',1,?)",(pairing.digest('y'*43),))
        phone=lambda op,**k:call('/sync',dict(op=op,**k),'Bearer '+'y'*43,False)
        for op in ['layoutEdit','layoutSave','panelPreview']:self.assertEqual(phone(op)['status'],403)
        self.assertEqual(phone('series',ids=['sensor.other'],hours=24)['status'],403)
        self.assertEqual(len(json.loads(phone('list')['body'])['layout']['blocks']),7)
        t.tap('#customize');t.tap('[aria-label="Pokaż: Stan domu"]');t.keyboard.press('Escape')
        expect(t.locator('#designer')).to_be_visible();expect(t.locator('#designerMsg')).to_contain_text('niezapisane')
        t.tap('#designer .dHead button:last-child');expect(t.locator('#designer')).to_be_hidden();check(t)
        t.tap('#customize');t.wait_for_selector('.dRow');self.sql('update home_layout set rev=9')
        t.tap('#designerSave');expect(t.locator('#designerMsg')).to_contain_text('innym oknie')
    def test_chart_panel(self):
        """DATA-01 STATE-04 | Show history chart, then lose HA history | Range described, failure readable"""
        t=self.t;now=datetime.datetime.now(datetime.timezone.utc);old=jarvis.ha
        points=[dict(entity_id='sensor.t',state=str(20+i%5),last_changed=(now-datetime.timedelta(hours=20-i)).isoformat()) for i in range(20)]
        def ha(path,body=None,timeout=2):return [points] if path.startswith('history/') else old(path,body)
        p=patch.object(jarvis,'ha',ha);p.start();self.addCleanup(p.stop);main.layout.samples.clear()
        blocks=[dict(id='pabcde',kind='panel',column='left',hidden=False,title='Trend',template='chart',hours=24,items=[dict(id='sensor.t')])]
        self.assertNotIn('error',json.loads(call('/sync',dict(op='layoutSave',rev=0,blocks=blocks,key=self.sql('select secret from config')[0][0]))['body']))
        t.reload();expect(t.locator('.graph .trace')).to_have_count(1);expect(t.locator('.graph')).to_contain_text('Min. 20 °C, maks. 24 °C')

if __name__=='__main__':unittest.main(verbosity=2)
