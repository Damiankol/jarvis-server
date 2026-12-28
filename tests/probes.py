"""Additional offline lifecycle checks using the same isolation layer."""
import journeys as j
from playwright.sync_api import expect
import unittest
class Lifecycle(j.Journey):
    def test_long_session(self):
        """TIME-06 OBSERVE-05 OBSERVE-04 | Stage 15 minutes by clock jumps and route cycles | No unbounded requests or duplicate controls across sampled intervals"""
        t=self.t
        for i in range(15):
            self.tab('settings');self.tab('home');t.clock.fast_forward(60000);t.wait_for_timeout(100)
            expect(t.locator('#tileGrid button')).to_have_count(1)
            expect(t.locator('#dock button')).to_have_count(5)
        self.assertLessEqual(len(self.ops('tiles')),31);self.assertLessEqual(len(self.ops('list')),16)
    def test_multiselect(self):
        """FORM-08 SCROLL-02 | Pin all then clear and save | Empty list restores auto selection"""
        t=self.t;self.tab('settings');t.tap('#tileEdit');t.wait_for_selector('#choices input')
        for c in t.locator('#choices input').all():c.check()
        t.tap('#chooser footer button:text-is("Automatycznie")');t.tap('#saveTiles')
        expect(t.locator('#chooser')).to_be_hidden()
        self.assertEqual(self.ops('tilesSave')[0][1]['pins'],[])
        self.assertEqual(self.sql('select selection from home_tiles'),[('[]',)])
    def test_reintroduced(self):
        """STATE-05 BOOT-03 RECOVER-06 | Clear HA fixture entities then restore | No stale values and correct new snapshot"""
        t=self.t;expect(t.locator('#inside')).to_contain_text('21')
        with j.patch.object(j.jarvis,'ha',return_value=[]):
            j.home.cache=None;t.tap('#house footer button');expect(t.locator('#inside')).to_have_text('—')
            expect(t.locator('#tileGrid button')).to_have_count(0)
        j.home.cache=None;t.tap('#house footer button');expect(t.locator('#inside')).to_contain_text('21')
    def test_qr_lifecycle(self):
        """TIMER-03 OBSERVE-01 LAYOUT-02 ORACLE-02 | Open QR and dismiss then return, revoke | Reachable cancel control and rejection of hidden timer control"""
        t=self.t;self.tab('settings');t.tap('#telButton');t.fill('#labelField','Test');t.tap('#createCode')
        expect(t.locator('#qrCode')).to_be_visible()
        t.locator('#cancelCode').scroll_into_view_if_needed()
        hit='e=>{let b=e.getBoundingClientRect();return e.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))}'
        self.assertTrue(t.locator('#cancelCode').evaluate(hit))
        css=t.add_style_tag(content='#cancelCode{visibility:hidden!important}')
        self.assertFalse(t.locator('#cancelCode').evaluate(hit));css.evaluate('e=>e.remove()')
        t.keyboard.press('Escape');self.tab('home');self.tab('settings');t.tap('#telButton')
        expect(t.locator('#cancelCode')).to_be_visible()
        t.tap('#cancelCode');expect(t.locator('#cancelCode')).to_be_hidden()
        self.assertEqual(self.sql('select count(*) from invite'),[(0,)])
    def test_navigation(self):
        """HA-07 NAV-05 RACE-06 | Delay lamp response while navigating and typing | Draft and selected view survive one service call"""
        t=self.t;t.wait_for_selector('#tileGrid button');self.hold='lampSet'
        self.waitop('lampSet',lambda:t.tap('#tileGrid button'));self.tab('bills');self.add('Later')
        self.release();t.wait_for_timeout(220)
        expect(t.locator('#titleText')).to_have_value('Later');expect(t.locator('#modal')).to_be_visible()
        expect(t.locator('body')).to_have_attribute('data-view','bills')
        self.assertEqual(len(self.ops('service')),1)
    def test_storage(self):
        """RECOVER-03 NAV-06 | Simulate storage failure then toggle theme | Session remains usable"""
        t=self.t;t.add_init_script("Storage.prototype.setItem=Storage.prototype.getItem=()=>{throw Error('disabled')}")
        t.reload();self.tab('settings');t.tap('[data-tone=linen]');expect(t.locator('html')).to_have_attribute('data-tone','linen');self.tab('calendar')
        expect(t.locator('#monthGrid')).to_be_visible()
    def test_data_batch(self):
        """DATA-08 | Submit CSV with a valid record followed by an invalid line | No partial inserts"""
        import catalog
        t=self.t;self.tab('settings');t.tap('#catalogBtn');t.wait_for_selector('#bookMsg')
        raw=';'.join(catalog.FIELDS)+'\nFee;Oboje;rocznie;10,99;stała;;;;2027-01-01;;\nbad'
        t.set_input_files('#sheet',dict(name='test.csv',mimeType='text/csv',buffer=raw.encode()))
        expect(t.locator('#bookMsg')).to_contain_text('wiersz')
        self.assertFalse(self.sql('select * from catalog'))

if __name__=='__main__':
    tests=unittest.TestSuite(Lifecycle(n) for n in vars(Lifecycle) if n.startswith('test_'))
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful())
