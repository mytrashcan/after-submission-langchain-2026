import json,tempfile,unittest
from pathlib import Path
import desk,inbox
from review import Ledger

class Inbox(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.e=json.loads((desk.ROOT/'examples/notice.json').read_text(encoding='utf8'))
    def send(self,answer='draft',**change):
        def judge(d,log):
            if answer is None: raise AssertionError('unexpected model call')
            return answer,'fixture','12월 18일 17시'
        return inbox.process(self.folder,{**self.e,**change},judge)
    def test_replay(self):
        i=self.send()['review_id']
        self.assertEqual(self.send(None)['status'],'silent')
        self.assertEqual(self.send(None,revision=2,source='전달')['status'],'hold')
        self.assertEqual(self.send('cancel',revision=2,notice='철회')['status'],'cancelled')
        self.assertEqual(self.send(None)['status'],'silent')
        db=Ledger(self.folder/'review.db')
        with self.assertRaises(ValueError): db.choose(i,'approved')
        db.close()
        self.assertNotIn('<form ',desk.page(self.folder,'test'))
    def test_conflict_and_resolution(self):
        self.send()
        self.assertEqual(self.send(None,notice='충돌')['status'],'hold')
        self.assertNotIn('name=choice',desk.page(self.folder,'test'))
    def test_updated_receipt_closes_active_draft(self):
        self.send()
        self.assertEqual(self.send('silent',receipt={**self.e['receipt'],'form':'v2'})['status'],'cancelled')
    def test_missing_evidence(self):
        self.assertEqual(self.send(notice='별도 공지 예정')['status'],'hold')
    def test_unknown_representative(self):
        self.assertEqual(self.send(None,notice='팀 대표만 보완 대상입니다.',receipt={**self.e['receipt'],'type':'팀'})['status'],'hold')
    def test_rejection_survives_restart(self):
        i=self.send()['review_id']
        db=Ledger(self.folder/'review.db')
        db.choose(i,'rejected');db.close()
        self.assertEqual(self.send(None)['status'],'silent')
        self.assertNotIn('<form ',desk.page(self.folder,'test'))

