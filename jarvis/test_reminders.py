import unittest,datetime as dt,sqlite3
import reminders as r,finance,pairing

class Alerts(unittest.TestCase):
    def setUp(self):
        self.db=db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        pairing.setup(db)
        db.execute("insert into phones values(1,'A',1,'x')")
        db.commit()
        finance.setup(db)
        r.setup(db)
        self.now=dt.datetime(2026,12,28,8,30)
        self.rule=dict(op='rule',kind='bill',days=[0,1],title='',clock='08:30',targets=[1])
        db.execute("insert into items values(1,'Fee','2026-12-29',1010,'A',0,null,null)")
    def poll(self,device=1,now=None):
        return r.poll(self.db,device,{'forecast':[]},now or self.now)['alerts']
    def test_delivery(self):
        r.manage(self.db,self.rule)
        self.assertFalse(self.poll(2))
        self.assertFalse(self.poll(now=self.now-dt.timedelta(minutes=1)))
        self.assertIn('10,10',self.poll()[0]['body'])
        self.db.execute('update items set done=1')
        self.assertFalse(self.poll())
    def test_filters(self):
        r.manage(self.db,dict(self.rule,title='Other'))
        self.assertFalse(self.poll())
        r.manage(self.db,dict(self.rule,id=1))
        r.manage(self.db,self.rule)
        self.assertEqual(len(self.poll()),1)
        for i in [1,2]:r.manage(self.db,dict(op='dropRule',id=i))
        self.assertFalse(self.poll())
    def test_late(self):
        r.manage(self.db,dict(self.rule,kind='late',days=[2]))
        for days,expected in [(1,0),(2,1),(3,0),(4,1)]:
            self.assertEqual(len(self.poll(now=self.now+dt.timedelta(days=days))),expected)
    def test_birthday(self):
        self.db.execute("update items set cents=0,day='2000-12-28'")
        self.db.execute("insert into birthdays values(1,'2000-12-28')")
        r.roll(self.db,self.now.date())
        r.manage(self.db,dict(self.rule,kind='event'))
        self.assertFalse(self.poll())
        r.manage(self.db,dict(self.rule,kind='birthday'))
        self.assertTrue(self.poll())
        r.roll(self.db,dt.date(2026,12,29))
        self.assertEqual(self.db.execute('select day from items').fetchone()[0],'2027-12-28')
    def test_validation(self):
        for fields in [dict(clock='24:00'),dict(targets=[2]),dict(days=[-1]),dict(kind='late',days=[0])]:
            with self.assertRaises(ValueError):r.manage(self.db,dict(self.rule,**fields))
    def test_short_february(self):
        r.manage(self.db,dict(self.rule,days=[29]))
        self.db.execute("insert into plans values('Spring','A','2027-03-01',1,500,1)")
        self.assertIn('Spring',self.poll(now=dt.datetime(2027,1,31,9))[0]['body'])
