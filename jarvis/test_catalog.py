import sqlite3,unittest,catalog

class CatalogTest(unittest.TestCase):
    def test_import(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('create table items(title,day,cents,owner)')
        row='Abonament;Oboje;rocznie;10,99;stała;;;;2027-01-01;;'
        raw=';'.join(catalog.FIELDS)+'\n'+row+'\n'+row
        def call(op):return catalog.run(db,dict(op=op,csv=raw))
        self.assertEqual(call('preview')['rows'][0]['cents'],1099)
        self.assertEqual(call('catalog')['rows'],[])
        self.assertEqual(call('import')['added'],1)
        self.assertEqual(call('import')['events'],0)
        self.assertEqual(db.execute('select cents from items').fetchall(),[(0,)])
        with self.assertRaises(ValueError):catalog.parse(raw+'\nbad')
