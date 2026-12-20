import tempfile,unittest
from pathlib import Path
from inbox import process
from review import Ledger

class Lifecycle(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.receipt=dict(id='T-21',type='팀',form='v1')
        self.original='팀은 동의서 v2를 12월 18일 17시까지 이메일로 제출하세요.'
        self.first=self.send(1,self.original,'draft')
        self.db=Ledger(self.folder/'review.db');self.addCleanup(self.db.close)
    def send(self,v,n,a,relation='none'):
        def judge(d,log):
            log.append(dict(tool='decide',relation=relation))
            return a,'model','12월 18일 17시'
        return process(self.folder,dict(receipt=self.receipt,notice=n,revision=v,source='공식'),judge)
    def test_duplicate_after_interruption(self):
        i=self.first['review_id']
        self.db.choose(i,'approved')
        def fail(d,log):raise TimeoutError()
        with self.assertRaises(TimeoutError):
            process(self.folder,dict(receipt=self.receipt,notice='제출 취소',revision=2,source='공식'),fail)
        self.assertEqual(self.send(3,self.original,'silent')['status'],'hold')
        with self.assertRaises(ValueError):self.db.export(i)
    def test_rejection_context(self):
        self.db.choose(self.first['review_id'],'rejected')
        r=self.send(2,'재안내 · '+self.original,'draft','unchanged')
        self.assertEqual(r['input'].get('rejected_notice'),self.original)
        self.assertEqual(r['status'],'silent')
    def test_exemption_closes_approval(self):
        self.db.choose(self.first['review_id'],'approved')
        r=self.send(2,'최종 대상은 개인 참가자뿐입니다. 팀 접수는 기존 서류를 인정합니다.','silent','ended')
        self.assertEqual(r['status'],'cancelled')
        with self.assertRaises(ValueError):self.db.export(self.first['review_id'])
    def test_newer_role_hold_blocks_old_notice(self):
        self.send(4,'팀 대표만 보완해야 합니다.','hold')
        r=self.send(3,'다시 안내합니다. '+self.original,'draft')
        self.assertEqual(r['status'],'silent')
    def test_unrelated_keeps_approval(self):
        self.db.choose(self.first['review_id'],'approved')
        r=self.send(2,'시상식 장소 변경 안내입니다. 서류 요건은 그대로입니다.','silent','unrelated')
        self.assertEqual(r['status'],'silent')
        self.assertTrue(self.db.export(self.first['review_id']))
    def test_unclear_silence_cannot_keep_approval(self):
        self.db.choose(self.first['review_id'],'approved')
        r=self.send(2,'개별 안내를 참고하세요.','silent','unclear')
        self.assertEqual(r['status'],'hold')
        with self.assertRaises(ValueError):self.db.export(self.first['review_id'])
    def test_block_during_timeout_then_recover(self):
        from desk import page
        i=self.first['review_id']
        self.db.choose(i,'approved')
        e=dict(receipt=self.receipt,notice='시상식장 위치만 변경',revision=3,source='공식')
        def timeout(d,log):
            with self.assertRaises(ValueError):self.db.export(i)
            self.assertNotIn('name=export',page(self.folder,'test'))
            raise TimeoutError()
        with self.assertRaises(TimeoutError):process(self.folder,e,timeout)
        self.assertEqual(self.send(2,'예전 안내','silent','unrelated')['status'],'silent')
        with self.assertRaises(ValueError):self.db.export(i)
        self.assertEqual(self.send(3,e['notice'],'silent','unrelated')['status'],'silent')
        self.assertTrue(self.db.export(i))
    def test_newer_withdrawal_wins_while_model_waits(self):
        i=self.first['review_id']
        def slow(d,log):
            with self.assertRaises(ValueError):self.db.choose(i,'approved')
            self.assertEqual(self.send(3,'보완 의무 철회','cancel','ended')['status'],'cancelled')
            return 'draft','late response','12월 18일 17시'
        e=dict(receipt=self.receipt,notice='갱신 · '+self.original,revision=2,source='공식')
        with self.assertRaises(RuntimeError):process(self.folder,e,slow)
        self.assertEqual(list(self.db.db.execute('select state from drafts')),[('cancelled',)])
    def test_reject_still_possible_during_check(self):
        i=self.first['review_id']
        def reject(d,log):
            self.db.choose(i,'rejected')
            return 'silent','late',''
        with self.assertRaises(RuntimeError):
            process(self.folder,dict(receipt=self.receipt,notice='추가 공지',revision=2,source='공식'),reject)
        with self.assertRaises(ValueError):self.db.export(i)

