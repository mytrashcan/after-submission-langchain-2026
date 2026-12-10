import json, os, re, shutil, tempfile, threading, unittest, urllib.parse, urllib.request
from email import policy
from email.parser import BytesParser
from pathlib import Path
from unittest.mock import patch

from desk import page
from intake_agent import (
    ROOT,
    assess_file,
    build_ics,
    inspect_local_folder,
    load_portfolio,
    parse_korean_deadline,
    parse_notice_file,
    triage_into_inbox,
)
from watch import Intake
import triage_demo


class Triage(unittest.TestCase):
    def setUp(self):
        self.portfolio_dir = ROOT / 'examples/portfolio'

    def test_parse_eml_html_and_inspect_local_folder(self):
        eml = parse_notice_file(self.portfolio_dir / 'incoming/01_donghwa_bounce.eml')
        self.assertEqual(eml['format'], 'eml')
        self.assertIn('장애인식개선', eml['subject'])
        self.assertIn('5월 8일 17시', eml['body'])

        html_doc = parse_notice_file(self.portfolio_dir / 'incoming/02_aifactory_9326.html')
        self.assertEqual(html_doc['format'], 'html')
        self.assertIn('2026년 12월 21일 20시', html_doc['body'])

        portfolio = load_portfolio(self.portfolio_dir)
        self.assertEqual(len(portfolio), 3)
        donghwa = next(x for x in portfolio if x['id'] == '장애인식개선-동화')
        inspected = inspect_local_folder(donghwa, self.portfolio_dir)
        self.assertTrue(inspected['exists'])
        self.assertIn('반송통지', inspected['missing_expected'])
        self.assertIn('저작권', inspected['missing_expected'])
        self.assertNotIn('전자책', inspected['missing_expected'])

    def test_ics_generation_and_edge_cases(self):
        # 1) ~ range closing date
        dt = parse_korean_deadline('2026년 5월 6일 ~ 2026년 5월 8일 17시까지')
        self.assertEqual((dt.year, dt.month, dt.day, dt.hour, dt.minute), (2026, 5, 8, 17, 0))
        ics = build_ics('장애인식개선-동화', '2026년 5월 6일 ~ 2026년 5월 8일 17시까지', '재접수').decode('utf-8')
        self.assertIn('BEGIN:VCALENDAR', ics)
        self.assertIn('DTSTART;TZID=Asia/Seoul:20260507T170000', ics)
        # 2) 정오 / HH:MM / (요일)
        self.assertEqual(parse_korean_deadline('12월 27일 정오'), parse_korean_deadline('2026년 12월 27일 12:00'))
        dt_noon = parse_korean_deadline('12월 27일 정오')
        self.assertEqual((dt_noon.month, dt_noon.day, dt_noon.hour, dt_noon.minute), (12, 27, 12, 0))
        ics_noon = build_ics('테스트', '12월 27일 정오', '점검').decode('utf-8')
        self.assertIn('DTSTART;TZID=Asia/Seoul:20261226T120000', ics_noon)
        dt_hhmm = parse_korean_deadline('12월 21일 20:00')
        self.assertEqual((dt_hhmm.month, dt_hhmm.day, dt_hhmm.hour, dt_hhmm.minute), (12, 21, 20, 0))
        dt_wk = parse_korean_deadline('5월 8일(금) 17시')
        self.assertEqual((dt_wk.month, dt_wk.day, dt_wk.hour, dt_wk.minute), (5, 8, 17, 0))
        # 3) Never invent default time when missing, and refuse ambiguous invalidated dates
        self.assertIsNone(parse_korean_deadline('5월 8일'))
        self.assertIsNone(parse_korean_deadline('새 기한 12월 27일 정오 (기존 29일 오후 5시는 무효)'))
        with self.assertRaises(ValueError):
            build_ics('모호함', '새 기한 12월 27일 정오 (기존 29일 오후 5시는 무효)', '확인')

    def test_watch_raw_file_drop_and_dedupe(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            intake = Intake(folder, portfolio_dir=self.portfolio_dir)
            src = self.portfolio_dir / 'incoming/01_donghwa_bounce.eml'
            shutil.copy2(src, intake.drop / src.name)
            # First scan records file stability signature, second scan processes it
            self.assertEqual(intake.scan(file_judge=triage_demo._offline_preview), [])
            self.assertEqual(intake.scan(file_judge=triage_demo._offline_preview), ['plan'])
            # Third scan skips duplicate identical file
            self.assertEqual(intake.scan(file_judge=triage_demo._offline_preview), [])
            html = page(folder, 'tok')
            self.assertIn('다단계 도구 호출 기록', html)
            self.assertIn('name=export_plan', html)
            self.assertIn('name=export_ics', html)

    def test_triage_http_export_eml_and_ics(self):
        with tempfile.TemporaryDirectory() as td, triage_demo.setup(Path(td), live=False) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = 'http://' + srv.host
            with urllib.request.urlopen(base + '/') as r:
                html = r.read().decode('utf-8')
            tok = re.search(r'name=key value="([^"]+)"', html).group(1)
            seq_eml = re.search(r'name=export_plan value="(\d+)"', html).group(1)
            seq_ics = re.search(r'name=export_ics value="(\d+)"', html).group(1)

            def post(data):
                req = urllib.request.Request(
                    base + '/',
                    data=urllib.parse.urlencode(data).encode('utf-8'),
                    method='POST',
                    headers={'Origin': base},
                )
                with urllib.request.urlopen(req) as r:
                    return r.status, r.read(), dict(r.headers)

            st, eml_bytes, hdrs = post({'key': tok, 'export_plan': seq_eml})
            self.assertEqual(st, 200)
            msg = BytesParser(policy=policy.default).parsebytes(eml_bytes)
            self.assertEqual(msg['X-Unsent'], '1')
            self.assertIn('장애인식개선-동화', msg['Subject'])
            self.assertNotIn('[확인 완료]', msg.get_content())
            self.assertNotIn('[판단 근거 요약]', msg.get_content())

            st2, ics_bytes, hdrs2 = post({'key': tok, 'export_ics': seq_ics})
            self.assertEqual(st2, 200)
            self.assertIn('text/calendar', hdrs2.get('Content-Type', ''))
            self.assertIn('BEGIN:VEVENT', ics_bytes.decode('utf-8'))
            srv.shutdown()

    def test_completed_dedupe_different_filename_and_folder_change(self):
        from general import finish
        with tempfile.TemporaryDirectory() as td:
            root_tmp = Path(td)
            pdir = root_tmp / 'portfolio'
            shutil.copytree(self.portfolio_dir, pdir)
            folder = root_tmp / 'inbox'
            Intake(folder, portfolio_dir=pdir)
            calls = []
            def spy_judge(meta, portfolio, base_dir):
                calls.append((meta['filename'], [p.get('completed', False) for p in portfolio]))
                return triage_demo._offline_preview(meta, portfolio, base_dir)
            src = pdir / 'incoming/01_donghwa_bounce.eml'
            r1 = triage_into_inbox(folder, src, portfolio_dir=pdir, judge=spy_judge)
            self.assertEqual(r1['status'], 'plan')
            self.assertEqual(len(calls), 1)
            # Mark completed, then drop identical bytes under a DIFFERENT filename -> must skip model call!
            finish(folder, r1['seq'], '재접수 발송 완료')
            renamed = pdir / 'incoming/copy_same_notice.eml'
            shutil.copy2(src, renamed)
            r2 = triage_into_inbox(folder, renamed, portfolio_dir=pdir, judge=spy_judge)
            self.assertEqual(r2['status'], 'silent')
            self.assertEqual(len(calls), 1)
            # Drop a NEW notice file -> model IS called and sees completed=True merged from review.db!
            new_notice = pdir / 'incoming/04_new_followup.txt'
            new_notice.write_text('장애인식개선 동화 공모전 추가 안내: 서명 확인', encoding='utf-8')
            triage_into_inbox(folder, new_notice, portfolio_dir=pdir, judge=spy_judge)
            self.assertEqual(len(calls), 2)
            self.assertTrue(calls[1][1][0])

    def test_followup_hold_blocks_exports_and_warns_and_empty_portfolio_holds(self):
        from progress_steps import export_draft, export_ics
        with tempfile.TemporaryDirectory() as td:
            root_tmp = Path(td)
            folder = root_tmp / 'inbox'
            Intake(folder)
            # Empty portfolio -> hold with setup guidance, no silent drop
            empty_file = root_tmp / 'notice.txt'
            empty_file.write_text('공지 원문 테스트', encoding='utf-8')
            r_empty = triage_into_inbox(folder, empty_file, portfolio_dir=folder, judge=lambda *a: self.fail('no call'))
            self.assertEqual(r_empty['status'], 'hold')
            self.assertIn('submissions.json', r_empty['reason'])

            # Plan -> export .eml -> follow-up hold -> blocks further .eml/.ics and warns about prior copy
            src = self.portfolio_dir / 'incoming/01_donghwa_bounce.eml'
            r1 = triage_into_inbox(folder, src, portfolio_dir=self.portfolio_dir, judge=triage_demo._offline_preview)
            self.assertEqual(r1['status'], 'plan')
            export_draft(folder, r1['seq'])
            followup = root_tmp / 'followup_hold.txt'
            followup.write_text('장애인식개선 동화 공모전 정정 공지 검토 중', encoding='utf-8')
            hold_judge = lambda m, p, b: dict(
                notice=m, model='mock', tools=[],
                decision=dict(matched_id='장애인식개선-동화', action='hold', reason='정정 여부 확인 필요', deadline='', email_needed=False, steps=[]),
            )
            r2 = triage_into_inbox(folder, followup, portfolio_dir=self.portfolio_dir, judge=hold_judge)
            self.assertEqual(r2['status'], 'hold')
            with self.assertRaises(ValueError):
                export_draft(folder, r1['seq'])
            with self.assertRaises(ValueError):
                export_ics(folder, r1['seq'])
            html = page(folder, 'tok')
            self.assertIn(f'plan-{r1["seq"]}.eml', html)

    def test_multistep_deep_agents_wire(self):
        try:
            import httpx2 as httpx
        except ImportError:
            self.skipTest('httpx2 not installed in stdlib-only run')
        notice_meta = parse_notice_file(self.portfolio_dir / 'incoming/01_donghwa_bounce.eml')
        portfolio = load_portfolio(self.portfolio_dir)
        seen = []

        def respond(client, request, **kwargs):
            body = json.loads(request.content)
            seen.append(body)
            msg = dict(role='assistant', content='done')
            if len(seen) == 1:
                msg.update(content=None, tool_calls=[
                    dict(id='c1', type='function', function=dict(name='read_incoming_file', arguments='{}')),
                    dict(id='c2', type='function', function=dict(name='list_my_submissions', arguments='{}')),
                ])
            elif len(seen) == 2:
                msg.update(content=None, tool_calls=[
                    dict(id='c3', type='function', function=dict(
                        name='inspect_submission_folder',
                        arguments=json.dumps(dict(submission_id='장애인식개선-동화')),
                    )),
                ])
            elif len(seen) == 3:
                msg.update(content=None, tool_calls=[
                    dict(id='c4', type='function', function=dict(
                        name='decide',
                        arguments=json.dumps(dict(
                            matched_id='장애인식개선-동화',
                            action='prepare',
                            reason='반송 재접수 대상이며 반송통지·저작권 서류가 누락됨',
                            deadline='2026년 5월 8일 17시',
                            email_needed=True,
                            steps=['반송통지 스캔본 준비', '저작권 동의서 준비'],
                        )),
                    )),
                ])
            data = dict(
                id='mock', object='chat.completion', created=1, model=body['model'],
                choices=[dict(index=0, message=msg, finish_reason='tool_calls' if len(seen) <= 3 else 'stop')],
            )
            return httpx.Response(200, json=data, request=request)

        env = dict(OPENAI_API_KEY='fake-key', OPENAI_MODEL='gpt-4o-mini', AGENT_PROVIDER='openai')
        with patch.dict(os.environ, env, clear=False), patch.object(httpx.Client, 'send', respond):
            os.environ.pop('CMD_API_KEY', None)
            out = assess_file(notice_meta, portfolio, self.portfolio_dir)
            self.assertEqual([t['tool'] for t in out['tools']], [
                'read_incoming_file', 'list_my_submissions', 'inspect_submission_folder', 'decide',
            ])
            self.assertEqual(out['decision']['matched_id'], '장애인식개선-동화')
            self.assertEqual(out['decision']['action'], 'prepare')
            self.assertEqual(len(seen), 4)
