import unittest,json,hashlib
from build_start import ROOT,build
class Reader(unittest.TestCase):
    def test_shipped_reader_matches_records(self):
        text=(ROOT/'START.html').read_text(encoding='utf8')
        self.assertEqual(text,build())
        for i in range(1,7):
            raw=(ROOT/'examples'/f'story-{i}.json').read_bytes()
            self.assertIn(hashlib.sha256(raw).hexdigest(),text)
            row=json.loads(raw)
            self.assertEqual(bool(row['proposal']),i not in (3,6))
        for name in ['01_donghwa_bounce','02_aifactory_9326','03_unrelated_photo_contest']:
            raw=(ROOT/'examples/triage'/(name+'.json')).read_bytes()
            self.assertIn(hashlib.sha256(raw).hexdigest(),text)
    def test_retest_same_evidence(self):
        def read(name):return json.loads((ROOT/'examples'/name).read_text(encoding='utf8'))
        old=read('fresh/05.json');new=read('deadline/0-1.json')
        self.assertEqual(old['input'],new['input'])
        self.assertEqual((old['status'],new['status']),('silent','draft'))

