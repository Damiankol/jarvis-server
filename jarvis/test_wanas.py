import json, tempfile, time, unittest
from pathlib import Path
from wanas import snapshot

class Vent(unittest.TestCase):
    def test_isolation_and_age(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'snapshot'
            opts={'wanas_enabled':True,'wanas_email':'example','wanas_password':'private'}
            self.assertEqual(snapshot({},path),{'state':'disabled'})
            self.assertEqual(snapshot(opts,path)['state'],'starting')
            path.write_text(json.dumps(dict(state='ok',rows=[dict(at=time.time()-400,key='raw'),dict(at=time.time())])))
            result=snapshot(opts,path)
            self.assertEqual([x['stale'] for x in result['rows']],[True,False])
            self.assertNotIn('private',str(result))
            self.assertNotIn('raw',str(result))

    def test_log(self):
        import startup, io, contextlib
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            startup.diagnostic('Error: private')
            startup.diagnostic('WANAS login user@example.org')
            startup.diagnostic('WANAS failure HTTP_403')
        self.assertEqual(out.getvalue(),'[WANAS] failure HTTP_403\n')
