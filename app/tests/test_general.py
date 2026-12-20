import tempfile,unittest
from watch import Intake
from general import plan
from desk import page
class General(unittest.TestCase):
    def test_uncertain_steps_are_conditional(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Intake(tmp).folder
            e=dict(mode='general',id='A',revision=1,notice='<원문>',source='공식',profile='사유 미확인',date='2026-05-06')
            plan(folder,e,lambda *_:dict(decision=dict(action='verify',reason='사유 확인',steps=['보내기'])))
            self.assertNotIn('class=resume',page(folder,'key'))
            view=page(folder,'key',True)
            self.assertIn('<details class=conditional>',view)
            self.assertIn('class=resume',view)
            self.assertNotIn('<원문>',view)
            plan(folder,dict(e,profile='정상 접수'),lambda *_:dict(decision=dict(action='silent',reason='완료',steps=[])))
            self.assertNotIn('class=resume',page(folder,'key',True))
    def test_preference_and_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Intake(tmp).folder
            event=dict(mode='general',id='video',revision=1,notice='수정 가능',source='공식',profile='수정 원함',date='2026-09-17')
            def answer(s,p):
                return dict(decision=dict(action='prepare' if p=='수정 원함' else 'silent',reason='profile',steps=['수정본 확인'] if p=='수정 원함' else []))
            self.assertEqual(plan(folder,event,answer)['status'],'plan')
            self.assertEqual(plan(folder,event,None)['status'],'silent')
            self.assertIn('할 일 1건',page(folder,'test'))
            self.assertEqual(plan(folder,dict(event,profile='수정 완료'),answer)['status'],'silent')
            self.assertNotIn('할 일 1건',page(folder,'test'))
            self.assertEqual(plan(folder,dict(event,source='전달'),None)['status'],'hold')

