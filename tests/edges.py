import journeys as j
from playwright.sync_api import expect
import unittest,time,datetime
class Edges(j.Journey):
    def test_timezone(self):
        """HA-05 TIME-05 | Inject Warsaw March and October DST transitions into calendar date arithmetic | End of month stays anchored through clock changes"""
        from zoneinfo import ZoneInfo
        z=ZoneInfo('Europe/Warsaw')
        anchor=datetime.date(2026,1,31)
        for day in [datetime.date(2026,3,29),datetime.date(2026,10,25)]:
            times=[datetime.datetime.combine(day,datetime.time(h),datetime.timezone.utc).astimezone(z) for h in range(4)]
            self.assertNotEqual(times[0].utcoffset(),times[-1].utcoffset())
            for stamp in times:self.assertEqual(j.finance.due(anchor,j.finance.month(stamp.date())).day,31)
    def test_reload_pending(self):
        """RECOVER-02 RECOVER-05 RACE-05 | Commit before ack then reload and release old response | One row after reload and next automatic poll"""
        t=self.t;self.add('Persistent');self.hold='add';self.waitop('add',lambda:t.tap('#submitBtn'))
        t.reload();expect(t.locator('#agenda')).to_contain_text('Persistent')
        self.release();t.clock.fast_forward(21000);t.wait_for_timeout(170)
        self.assertEqual(self.sql("select count(*) from items where title='Persistent'"),[(1,)])
        expect(t.locator('#agenda .item')).to_have_count(1)
    def test_restore(self):
        """NAV-02 NAV-03 OBSERVE-06 | Search, dismiss with Close, immediately open another tab | Prompt and settled selection follow latest intent"""
        t=self.t;self.tab('settings');t.tap('#tileEdit');t.wait_for_selector('#choices input')
        t.fill('#searchTiles','sensor.t');t.tap('#chooser footer button:text-is("Zamknij")')
        start=time.monotonic();self.tab('reports')
        expect(t.locator('#money')).to_be_visible()
        self.trace.append(['reports_ms',round((time.monotonic()-start)*1000)])
        self.tab('bills')
        for ms in [0,80,500]:
            t.wait_for_timeout(ms);expect(t.locator('body')).to_have_attribute('data-view','bills')
    def test_cancel_expiry(self):
        """TIME-04 TIMER-04 | Cancel one second before expiry and advance wall clock | No stale invite or resurrected control"""
        t=self.t;self.tab('settings');t.tap('#telButton');t.fill('#labelField','Test')
        with j.patch.object(j.pairing,'time') as clock:
            clock.time.return_value=1000;t.tap('#createCode');expect(t.locator('#qrCode')).to_be_visible()
            clock.time.return_value=1119;t.clock.fast_forward(119000);t.tap('#cancelCode')
            clock.time.return_value=1122;t.clock.fast_forward(5000);expect(t.locator('#qrCode')).to_be_hidden()
            self.assertFalse(self.sql('select * from invite'))
    def test_migration(self):
        """RECOVER-04 | Recreate previous item schema, load panel twice | Original balance and ID retained through upgrade"""
        t=self.t
        self.sql("alter table items rename to old_items")
        self.sql("create table items(id integer primary key autoincrement,title text,day text,cents integer,owner text,done integer default 0)")
        self.sql("insert into items(id,title,day,cents,owner,done) select id,title,day,cents,owner,done from old_items")
        for _ in range(2):
            t.reload();expect(t.locator('#total')).to_contain_text('123,45')
            self.assertEqual(self.sql("select id,cents,payer from items"),[(1,12345,None)])
if __name__=='__main__':
    tests=unittest.TestSuite(Edges(n) for n in vars(Edges) if n.startswith('test_'))
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful())
