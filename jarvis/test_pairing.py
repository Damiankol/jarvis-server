import sqlite3,unittest,pairing
from unittest.mock import patch
class PairTests(unittest.TestCase):
 def setUp(self):
  self.db=sqlite3.connect(':memory:')
  self.addCleanup(self.db.close)
  pairing.setup(self.db)
 def issue(self,secret):
  with patch.object(pairing.secrets,'token_urlsafe',return_value=secret):
   pairing.manage(self.db,dict(op='invite',url='https://ha.example.org',label='Test'))
 def test_expired(self):
  with patch.object(pairing.time,'time',return_value=100):self.issue('a'*43)
  with patch.object(pairing.time,'time',return_value=220):self.assertIsNone(pairing.redeem(self.db,'Pair '+'a'*43))
 def test_replace_cancel(self):
  self.issue('a'*43);self.issue('b'*43)
  self.assertIsNone(pairing.redeem(self.db,'Pair '+'a'*43))
  pairing.manage(self.db,dict(op='cancel'))
  self.assertIsNone(pairing.redeem(self.db,'Pair '+'b'*43))
 def test_isolation(self):
  phones=[]
  for s in ['a'*43,'b'*43]:
   self.issue(s)
   phones.append('Bearer '+pairing.redeem(self.db,'Pair '+s))
   self.assertIsNone(pairing.redeem(self.db,'Pair '+s))
  pairing.manage(self.db,dict(op='revoke',id=1))
  self.assertFalse(pairing.authorized(self.db,phones[0]))
  self.assertTrue(pairing.authorized(self.db,phones[1]))
