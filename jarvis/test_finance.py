import sqlite3,unittest,datetime as dt
import finance as f
class Finance(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.now=dt.date(2026,12,28)
        f.setup(self.db)
        self.plan=dict(op='plan',anchor='2026-12-31',step=1,title='Test',owner='A',cents=2000)
        f.change(self.db,self.plan,self.now)
    def test_calendar(self):
        for i in range(2):
            r=f.generate(self.db,self.now)
            self.assertEqual(r['forecast'],[dict(title='Test',day='2027-01-31',cents=2000)])
        r=f.generate(self.db,dt.date(2027,2,1))
        self.assertEqual(r['forecast'][0]['day'],'2027-03-31')
        self.assertEqual(self.db.execute('select day from items order by day').fetchall(),[('2026-12-31',),('2027-01-31',),('2027-02-28',)])
    def test_manual(self):
        self.db.execute("insert into items(title,day,cents) values('Test','2027-01-12',3000)")
        self.assertEqual([x['cents'] for x in f.generate(self.db,self.now)['forecast']],[3000])
        f.generate(self.db,dt.date(2027,1,1))
        self.assertEqual(self.db.execute('select count(*) from items').fetchone()[0],2)
    def test_pause(self):
        f.change(self.db,dict(op='pause',title='Test'),self.now)
        self.assertFalse(f.generate(self.db,self.now)['forecast'])
    def test_paid(self):
        f.generate(self.db,self.now)
        req=dict(op='set',id=1,done=1,paid='2026-11-15',payer='B',cents=1570)
        f.change(self.db,req,self.now)
        self.assertEqual(self.db.execute('select owner,payer,paid,cents from items').fetchone(),('A','B','2026-11-15',1570))
        f.change(self.db,dict(req,done=0),self.now)
        self.assertEqual(self.db.execute('select payer,paid from items').fetchone(),(None,None))
    def test_intervals(self):
        for step in (3,6,12):
            f.change(self.db,dict(self.plan,step=step),self.now)
            self.assertFalse(f.generate(self.db,self.now)['forecast'])
            self.assertTrue(f.generate(self.db,dt.date(2027,step-1,1))['forecast'])
