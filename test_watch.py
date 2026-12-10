import unittest,tempfile,json
from watch import Intake
from story import events
from desk import page
class Watch(unittest.TestCase):
    def test_drop_restart_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            w=Intake(tmp)
            f=w.drop/'01.notice.json'
            (w.drop/'private.json').write_text('{}')
            f.write_text(json.dumps(events[0]))
            def judge(d,log):
                if d['revision']==1:return 'hold','wait',''
                return 'draft','target','12월 18일 17시'
            self.assertEqual(w.scan(judge),[])
            self.assertEqual(w.scan(judge),['hold'])
            w=Intake(tmp)
            w.scan(judge);self.assertEqual(w.scan(judge),[])
            f.write_text(json.dumps(events[1]))
            w.scan(judge);self.assertEqual(w.scan(judge),['draft'])
            self.assertIn('확인 보류 0건',page(w.folder,'test'))

