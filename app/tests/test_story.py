import tempfile,unittest
from pathlib import Path
import story,desk
from review import Ledger

class Story(unittest.TestCase):
    def test_followup_and_revocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for i,expected in enumerate(story.expected):
                row=story.step(folder,i)
                self.assertEqual(row['status'],expected)
                if i==0:self.assertIn('확인 보류 1건',desk.page(folder,'test'))
                if i==1:
                    self.assertIn('확인 보류 0건',desk.page(folder,'test'))
                    self.assertIn('previous_unresolved_notice',row['input'])
                    db=Ledger(folder/'review.db')
                    db.choose(row['review_id'],'approved');db.close()
            db=Ledger(folder/'review.db')
            self.assertEqual(list(db.db.execute('select action from history order by seq')),[('pending',),('approved',),('cancelled',)])
            with self.assertRaises(ValueError):db.choose(1,'approved')
            db.close()

