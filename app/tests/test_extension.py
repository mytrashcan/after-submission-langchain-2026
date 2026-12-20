"""Replay the archived 9326 notice and the official Dec 20 amendment offline."""
import json
import tempfile
import unittest
from pathlib import Path

from desk import page
from intake_agent import ROOT, triage_into_inbox
from progress_steps import export_ics
from watch import Intake


class DeadlineExtension(unittest.TestCase):
    def test_announcement_272(self):
        base = ROOT / 'examples/portfolio'
        extension = ROOT / 'examples/extension'
        inputs = [
            (base / 'incoming/02_aifactory_9326.html', ROOT / 'examples/triage/02_aifactory_9326.json'),
            (extension / 'notice272.txt', extension / 'notice272.json'),
        ]
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            Intake(folder, portfolio_dir=base)
            for notice, trace in inputs:
                recorded = json.loads(trace.read_text(encoding='utf8'))

                def replay(meta, portfolio, directory):
                    self.assertEqual(meta['sha256'], recorded['notice']['sha256'])
                    return recorded

                row = triage_into_inbox(folder, notice, base, replay)
                self.assertEqual(row['status'], 'plan')
                self.assertEqual(row['event']['id'], 'AIFactory-9326')
            self.assertEqual(row['event']['revision'], 2)
            self.assertIn('12월 22일(화) 오후 8시', row['steps'][0])
            self.assertNotIn('name=export_ics', page(folder, 'test'))
            with self.assertRaisesRegex(ValueError, 'Multiple deadlines'):
                export_ics(folder, row['seq'])
            print('9326 · 12월 21일 → 22일 20시 KST · 새 준비표 생성 · 복수 기한 일정 저장 보류')


if __name__ == '__main__':
    unittest.main()
