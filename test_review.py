import tempfile, unittest
from pathlib import Path
from review import Ledger

class Review(unittest.TestCase):
    def test_restart_and_withdrawal(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'review.db'
            db=Ledger(path)
            i=db.add('A','first')
            db.choose(i,'approved')
            db.close()
            db=Ledger(path)
            db.cancel('A')
            with self.assertRaises(ValueError): db.choose(i,'approved')
            self.assertEqual(list(db.db.execute('select action from history order by seq')),[('pending',),('approved',),('cancelled',)])
            db.close()
    def test_stale_and_rejection(self):
        db=Ledger(':memory:')
        old=db.add('B','old')
        new=db.add('B','new')
        with self.assertRaises(ValueError): db.choose(old,'approved')
        db.choose(new,'rejected')
        with self.assertRaises(ValueError): db.choose(new,'approved')
        db.close()

