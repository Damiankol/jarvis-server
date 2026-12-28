import sqlite3,unittest,datetime as dt,io,json
from PIL import Image
import invoices,documents,finance

class InvoiceTest(unittest.TestCase):
    def setUp(self):
        db=self.db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        finance.setup(db)
        documents.setup(db)
        db.execute('create table requests(uid text primary key)')
        db.execute("insert into plans values('Internet','A','2026-12-30',1,12500,1)")
        self.now=dt.date(2026,12,25)
        finance.generate(db,self.now)
        self.req=dict(uid='unique001',title='Internet domowy',owner='B',day='2026-12-29',cents=12990,number='AB/1',seller='ISP',fingerprint='0'*64)
        self.req['target']=invoices.matches(db,self.req)[0]
    def test_existing(self):
        for i in range(2):self.assertIsNone(invoices.save(self.db,self.req))
        self.assertEqual(self.db.execute('select title,owner,day,cents from items').fetchall(),[('Internet','A','2026-12-29',12990)])
        self.assertEqual(self.db.execute('select cents from plans').fetchone()[0],12500)
    def test_fingerprints(self):
        invoices.save(self.db,self.req)
        for override in [dict(number=''),dict(fingerprint='1'*64)]:
            self.assertIn('już zapisana',invoices.save(self.db,dict(self.req,uid='unique002',target=None,**override)))
    def test_paid(self):
        self.db.execute('update items set done=1')
        self.assertIn('opłacony',invoices.save(self.db,self.req))
    def test_stale(self):
        self.db.execute('update items set cents=13000')
        self.assertIn('zmianie',invoices.save(self.db,self.req))
    def test_future(self):
        f=dict(self.req,day='2027-01-21')
        f['target']=invoices.matches(self.db,f)[0]
        self.assertEqual(f['target']['id'],0)
        invoices.save(self.db,f)
        finance.generate(self.db,dt.date(2027,1,1))
        self.assertEqual(self.db.execute('select count(*) from items').fetchone()[0],2)
    def test_vendor(self):
        self.db.execute('insert into catalog values(?,?)',('internet',json.dumps(dict(title='Internet',seller='ISP'))))
        self.assertIn('dostawca',invoices.matches(self.db,dict(self.req,title='Abonament'))[0]['reason'])
    def test_pdf(self):
        out=io.BytesIO()
        img=Image.new('RGB',(90,140),'white')
        img.save(out,'PDF',save_all=True,append_images=[img])
        raw=documents.clean(documents.encode(out.getvalue()))
        self.assertEqual(documents.pdf_page(raw,1)['pages'],2)
        with self.assertRaises(ValueError):documents.pdf_page(raw,2)
        with self.assertRaises(ValueError):documents.clean(documents.encode(b'%PDF-corrupt'))
