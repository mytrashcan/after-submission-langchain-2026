import unittest
from demo import run

class Replay(unittest.TestCase):
    def setUp(self):
        self.rows=run()
    def test_decisions(self):
        self.assertEqual([r['status'] for r in self.rows],
            ['draft','silent','silent','silent','hold','rejected','cancelled','draft'])
    def test_personalization(self):
        a,b=self.rows[0],self.rows[2]
        self.assertEqual(a['input']['notice'],b['input']['notice'])
        self.assertTrue(a['draft'])
        self.assertFalse(b['draft'])
    def test_revocation(self):
        self.assertFalse(self.rows[0]['active'])
        self.assertTrue(self.rows[-1]['active'])
        self.assertFalse(any(r['sent'] for r in self.rows))
        self.assertFalse(self.rows[5]['draft'])
    def test_evidence(self):
        a=self.rows[0]
        self.assertIn('EX-01',a['draft'])
        self.assertIn('12월 18일 18시',a['draft'])

