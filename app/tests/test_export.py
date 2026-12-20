import tempfile,threading,unittest
from pathlib import Path
from email import policy
from email.parser import BytesParser
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
import story,desk
from review import Ledger
from inbox import process

class Export(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        story.step(self.folder,0);self.row=story.step(self.folder,1)
        self.db=Ledger(self.folder/'review.db');self.addCleanup(self.db.close)
        self.i=self.row['review_id']
    def test_export_warning_survives_later_events(self):
        self.db.choose(self.i,'approved')
        self.db.export(self.i);self.db.export(self.i)
        with self.assertRaises(ValueError):self.db.acknowledge(self.i)
        story.step(self.folder,4);story.step(self.folder,5)
        html=desk.page(self.folder,'key')
        self.assertIn('파일 생성 2회',html)
        self.assertIn(f'draft-{self.i}.eml',html)
        self.db.acknowledge(self.i)
        with self.assertRaises(ValueError):self.db.acknowledge(self.i)
        with self.assertRaises(ValueError):self.db.export(self.i)
        self.assertNotIn('name=ack',desk.page(self.folder,'key'))
        self.assertIn('이전 파일 주의 안내 확인',desk.page(self.folder,'key'))
    def test_no_warning_without_export(self):
        self.db.choose(self.i,'approved')
        story.step(self.folder,4)
        self.assertNotIn('name=ack',desk.page(self.folder,'key'))
        with self.assertRaises(ValueError):self.db.acknowledge(self.i)
    def test_download_and_stale_browser(self):
        srv=desk.server(self.folder)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        origin='http://'+srv.host
        def download():
            return urlopen(Request(origin+'/',urlencode(dict(key=srv.token,export=self.i)).encode(),{'Origin':origin}),timeout=3)
        with self.assertRaises(HTTPError) as err:download()
        self.assertEqual(err.exception.code,409)
        self.assertIn("최신 상태 확인하기",err.exception.read().decode())
        self.db.choose(self.i,'approved')
        with download() as response:
            msg=BytesParser(policy=policy.default).parsebytes(response.read())
            self.assertEqual(msg['X-Unsent'],'1')
            self.assertIn('A-17',msg['Subject']);self.assertIn('동의서 v2',msg.get_content())
            self.assertIsNone(msg['To']);self.assertFalse(list(msg.iter_attachments()))
            self.assertNotIn('수신처 확인 필요',msg.get_content())
        story.step(self.folder,4)
        with self.assertRaises(HTTPError) as err:download()
        self.assertEqual(err.exception.code,409)
        self.assertNotIn('name=export',desk.page(self.folder,'test'))
    def test_rejection(self):
        self.db.choose(self.i,'rejected')
        with self.assertRaises(ValueError):self.db.export(self.i)
    def test_conflict_blocks_old_approval(self):
        self.db.choose(self.i,'approved')
        changed=dict(story.events[1],notice='같은 차수인데 내용이 다릅니다.')
        self.assertEqual(process(self.folder,changed)['status'],'hold')
        with self.assertRaises(ValueError):self.db.export(self.i)
    def test_forwarded_rumor_keeps_approval(self):
        self.db.choose(self.i,'approved')
        process(self.folder,dict(story.events[4],source='전달'))
        self.assertTrue(self.db.export(self.i))
    def test_deadline_change_overrides_false_silence(self):
        self.db.choose(self.i,'approved')
        changed=dict(story.events[4],notice='동의서 v2 이메일 마감을 12월 20일 11시로 변경합니다.')
        row=process(self.folder,changed,lambda *_:('silent','same obligation',''))
        self.assertEqual(row['status'],'hold')
        with self.assertRaises(ValueError):self.db.export(self.i)
    def test_old_deadline_cannot_be_reused(self):
        changed=dict(story.events[4],notice='동의서 v2 이메일 마감은 12월 18일 17시에서 12월 20일 11시로 변경합니다.')
        row=process(self.folder,changed,lambda *_:('draft','old time','12월 18일 17시'))
        self.assertEqual(row['status'],'hold')
        with self.assertRaises(ValueError):self.db.choose(self.i,'approved')

