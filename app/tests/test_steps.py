import tempfile,unittest,sqlite3
from pathlib import Path
from watch import Intake
from general import plan,finish
from desk import page
from progress_steps import toggle,history,export_draft,export_history
from email.parser import BytesParser
from email import policy
class Steps(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.f=Intake(Path(t.name)).folder
        self.e=dict(mode='general',id='A',revision=1,notice='공식',source='공식',profile='수정 희망',date='2026-05-06')
        self.j=lambda *_:dict(decision=dict(action='prepare',reason='필요',steps=['<자료>','확인']))
        plan(self.f,self.e,self.j)
    def test_persist_undo_and_stale(self):
        _,log=toggle(self.f,1,0,0)
        self.assertIn('준비 항목 1 / 2 확인',page(self.f,'k'))
        self.assertIn('&lt;자료&gt;',page(self.f,'k'))
        self.assertNotIn('<자료>',page(self.f,'k'))
        with self.assertRaises(ValueError):toggle(self.f,1,0,0)
        toggle(self.f,1,1,0)
        self.assertIn('할 일 1건',page(self.f,'k'))
        toggle(self.f,1,0,log[-1][0])
        self.assertIn('확인 취소',page(self.f,'k'))
        db=sqlite3.connect(self.f/'review.db')
        try:self.assertEqual([x[2] for x in history(db)[1]],[1,1,0])
        finally:db.close()
    def test_finish_freezes(self):
        toggle(self.f,1,0,0);finish(self.f,1,'완료')
        with self.assertRaises(ValueError):toggle(self.f,1,1,0)
        html=page(self.f,'k')
        self.assertNotIn('class=step>',html)
        self.assertIn('준비 항목 1 / 2 확인',html)
    def test_replacement_is_fresh(self):
        toggle(self.f,1,0,0)
        plan(self.f,dict(self.e,revision=2,notice='정정'),self.j)
        with self.assertRaises(ValueError):toggle(self.f,1,1,0)
        self.assertIn('준비 항목 0 / 2 확인',page(self.f,'k'))
        toggle(self.f,2,1,0)
    def test_duplicate_and_unofficial_keep_progress(self):
        toggle(self.f,1,0,0)
        plan(self.f,self.e,None);plan(self.f,dict(self.e,source='미확인'),None)
        toggle(self.f,1,1,0)
        self.assertIn('준비 항목 2 / 2 확인',page(self.f,'k'))
    def test_conflict_requires_new_revision(self):
        for e in [dict(self.e,notice='충돌'),self.e,dict(self.e,profile='상황 변경')]:
            self.assertEqual(plan(self.f,e,None)['status'],'hold')
        with self.assertRaises(ValueError):toggle(self.f,1,0,0)
        with self.assertRaises(ValueError):finish(self.f,1,'완료')
        self.assertNotIn('class=step>',page(self.f,'k'))
        self.assertEqual(plan(self.f,dict(self.e,revision=2),self.j)['status'],'plan')
    def test_invalid(self):
        for idx in [-1,2]:
            with self.assertRaises(ValueError):toggle(self.f,1,idx,0)
        with self.assertRaises(ValueError):toggle(self.f,999,0,0)
    def test_timeout_then_retry(self):
        e=dict(self.e,revision=3,notice='새 요구')
        def fail(*args):
            with self.assertRaises(ValueError):toggle(self.f,1,0,0)
            with self.assertRaises(ValueError):finish(self.f,1,'완료')
            raise TimeoutError()
        with self.assertRaises(TimeoutError):plan(self.f,e,fail)
        self.assertEqual(plan(self.f,dict(self.e,revision=2),None)['status'],'silent')
        view=page(self.f,'k')
        self.assertIn('읽기 전용',view)
        self.assertNotIn('name=finish',view)
        with self.assertRaises(ValueError):toggle(self.f,1,0,0)
        plan(self.f,e,self.j)
        self.assertIn('name=finish',page(self.f,'k'))
    def test_late_result_cannot_restore(self):
        def late(*args):
            plan(self.f,dict(self.e,revision=3),lambda *_:dict(decision=dict(action='silent',reason='취소',steps=[])))
            return self.j()
        with self.assertRaises(RuntimeError):plan(self.f,dict(self.e,revision=2),late)
        self.assertNotIn('name=finish',page(self.f,'k'))
        with self.assertRaises(ValueError):finish(self.f,1,'완료')
    def test_email_plan_export_and_locks(self):
        # Default notice has no email keyword -> no export button and ValueError
        self.assertNotIn('name=export_plan',page(self.f,'k'))
        with self.assertRaises(ValueError):export_draft(self.f,1)
        # Email-based public notice -> export button appears and .eml reflects checked items
        e2=dict(self.e,id='B',notice='5월 8일 17시까지 이메일로 재접수하세요.')
        plan(self.f,e2,self.j)
        self.assertIn('name=export_plan',page(self.f,'k'))
        toggle(self.f,2,0,0)
        raw=export_draft(self.f,2)
        msg=BytesParser(policy=policy.default).parsebytes(raw)
        self.assertEqual(msg['X-Unsent'],'1')
        self.assertIsNone(msg['To'])
        self.assertIn('[제출] B',msg['Subject'])
        body=msg.get_content()
        self.assertIn('B 관련 제출 자료',body)
        # Internal checklist status and model reasoning must NOT leak into outgoing email body
        self.assertNotIn('[확인 완료]',body)
        self.assertNotIn('[판단 근거 요약]',body)
        self.assertIn('메일 초안 저장 (.eml)',page(self.f,'k'))
        # Finish task -> export must be blocked
        finish(self.f,2,'재접수 완료')
        with self.assertRaises(ValueError):export_draft(self.f,2)
        self.assertNotIn('name=export_plan',page(self.f,'k'))
