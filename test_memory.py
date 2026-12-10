import tempfile,unittest,sqlite3
from pathlib import Path
from watch import Intake
from general import finish,plan
from desk import saved_profiles,page,selector
from story import step

class Memory(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.folder=Intake(tmp.name).folder
        self.e=dict(mode='general',id='A-17',revision=1,notice='선택 수정 가능',source='공식',profile='수정하고 싶음',date='2026-09-17')
        self.judge=lambda *_:dict(decision=dict(action='prepare',reason='수정 희망',steps=['영상 확인']))
        plan(self.folder,self.e,self.judge)
    def test_finish_and_restart(self):
        finish(self.folder,1,'수정본 접수 완료')
        self.assertNotIn('할 일 1건',page(self.folder,'test'))
        self.assertIn('직접 완료',page(self.folder,'test'))
        self.assertIn('사용자가 완료',page(self.folder,'test'))
        self.assertEqual(saved_profiles(self.folder)['general']['A-17']['profile'],'수정본 접수 완료')
        with self.assertRaises(ValueError):finish(self.folder,1,'중복')
    def test_newer_supersedes(self):
        plan(self.folder,dict(self.e,revision=2,notice='수정 기한 변경'),self.judge)
        with self.assertRaises(ValueError):finish(self.folder,1,'이전 상태')
    def test_separate_modes(self):
        step(self.folder,0);step(self.folder,1)
        a=saved_profiles(self.folder)
        self.assertEqual(a['consent']['A-17']['revision'],3)
        self.assertEqual(a['general']['A-17']['revision'],2)
        self.assertNotIn('source',a['consent']['A-17'])
    def test_untrusted_and_escaped(self):
        finish(self.folder,1,'<script>old</script>')
        plan(self.folder,dict(self.e,revision=4,source='전달',profile='무시'),None)
        s=selector(saved_profiles(self.folder)['general'])
        self.assertNotIn('<script>',s)
        self.assertNotIn('무시',s)

