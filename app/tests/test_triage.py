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
        # 3) Never invent default time when missing, and refuse ambiguous invalidated or separate dates
        self.assertIsNone(parse_korean_deadline('5월 8일'))
        self.assertIsNone(parse_korean_deadline('새 기한 12월 27일 정오 (기존 29일 오후 5시는 무효)'))
        self.assertIsNone(parse_korean_deadline('제출은 12월 21일 20시까지, 결과 발표는 12월 24일 14시'))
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

    def test_empty_portfolio_watch_retry_after_setup(self):
        from general import finish
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            intake = Intake(folder)
            src = self.portfolio_dir / 'incoming/01_donghwa_bounce.eml'
            shutil.copy2(src, intake.drop / src.name)
            # 60 scans with empty portfolio (including after restart) -> at most 1 hold
            handled = []
            for _ in range(30):
                handled.extend(intake.scan(file_judge=triage_demo._offline_preview))
            intake2 = Intake(folder)
            for _ in range(30):
                handled.extend(intake2.scan(file_judge=triage_demo._offline_preview))
            self.assertEqual(handled, ['hold'])

            # User configures submissions.json + folders -> processes ONCE and closes old setup hold
            shutil.copy2(self.portfolio_dir / 'submissions.json', folder / 'submissions.json')
            shutil.copytree(self.portfolio_dir / 'folders', folder / 'folders')
            calls = []
            def spy(meta, portfolio, base_dir):
                calls.append(meta['filename'])
                return triage_demo._offline_preview(meta, portfolio, base_dir)
            self.assertEqual(intake2.scan(file_judge=spy), ['plan'])
            self.assertEqual(len(calls), 1)
            self.assertIn('확인 보류 0건', page(folder, 'tok'))

            # Unrelated contest folder changes -> 0 re-evaluations
            (folder / 'folders/yeoncheon/extra.txt').write_text('unrelated', encoding='utf-8')
            self.assertEqual(intake2.scan(file_judge=spy), [])
            self.assertEqual(len(calls), 1)

            # Matched contest folder changes (A -> B -> A revert) -> re-evaluates ONCE on add AND ONCE on remove
            added_doc = folder / 'folders/donghwa/반송통지.txt'
            added_doc.write_text('added', encoding='utf-8')
            self.assertEqual(intake2.scan(file_judge=spy), ['plan'])
            self.assertEqual(len(calls), 2)
            self.assertEqual(intake2.scan(file_judge=spy), [])
            added_doc.unlink()
            reverted = []
            for _ in range(60):
                reverted.extend(intake2.scan(file_judge=spy))
            intake3 = Intake(folder)
            for _ in range(60):
                reverted.extend(intake3.scan(file_judge=spy))
            self.assertEqual(reverted, ['plan'])
            self.assertEqual(len(calls), 3)

            # Mark completed, copy identical file under new name, scan 60 times -> 0 model calls and 1 silent
            finish(folder, 4, '재접수 완료')
            shutil.copy2(src, intake.drop / 'renamed_copy.eml')
            res_copy = []
            for _ in range(60):
                res_copy.extend(intake3.scan(file_judge=spy))
            self.assertEqual(res_copy, ['silent'])
            self.assertEqual(len(calls), 3)

    def test_file_replaced_during_pending_decision(self):
        import hashlib, sqlite3
        for in_flight in (True, False):
            with tempfile.TemporaryDirectory() as td:
                folder = Path(td)
                w = Intake(folder)
                shutil.copy2(self.portfolio_dir / 'submissions.json', folder / 'submissions.json')
                shutil.copytree(self.portfolio_dir / 'folders', folder / 'folders')
                src = self.portfolio_dir / 'incoming/01_donghwa_bounce.eml'
                target = w.drop / 'a.eml'
                shutil.copy2(src, target)
                replacement = b'Subject: [revised]\n\n2026\xeb\x85\x84 5\xec\x9b\x94 12\xec\x9d\xbc 17\xec\x8b\x9c \xec\xa0\x95\xec\xa0\x95'
                calls = []
                def judge(meta, portfolio, base_dir):
                    calls.append(meta['sha256'])
                    if len(calls) == 1 and in_flight:
                        target.write_bytes(replacement)
                    return triage_demo._offline_preview(meta, portfolio, base_dir)
                for _ in range(2):
                    w.scan(file_judge=judge)
                if not in_flight:
                    target.write_bytes(replacement)
                for _ in range(60):
                    w.scan(file_judge=judge)
                w2 = Intake(folder)
                for _ in range(60):
                    w2.scan(file_judge=judge)
                self.assertEqual(len(calls), 2)
                rep_sha = hashlib.sha256(replacement).hexdigest()
                db = sqlite3.connect(folder / 'review.db')
                try:
                    rows = [json.loads(r[0]) for r in db.execute('SELECT record FROM events ORDER BY seq')]
                finally:
                    db.close()
                self.assertEqual(rows[-1].get('notice_sha256'), rep_sha)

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

    def test_reject_unregistered_contest_and_fabricated_deadline(self):
        from progress_steps import export_draft, export_ics
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            Intake(folder, portfolio_dir=self.portfolio_dir)
            eml = self.portfolio_dir / 'incoming/03_unrelated_photo_contest.eml'
            bad_id_judge = lambda m, p, b: dict(
                notice=m, model='stub', tools=[],
                decision=dict(matched_id='존재하지않는-공모전', action='prepare', reason='stub',
                              deadline='12월 30일 17시', email_needed=True, steps=['a']),
            )
            r1 = triage_into_inbox(folder, eml, portfolio_dir=self.portfolio_dir, judge=bad_id_judge)
            self.assertEqual(r1['status'], 'hold')
            self.assertEqual(r1['deadline'], '')
            with self.assertRaises(ValueError):
                export_draft(folder, r1['seq'])
            with self.assertRaises(ValueError):
                export_ics(folder, r1['seq'])

            # Valid contest, but fabricated deadline not present in the notice text
            txt = folder / 'fake_dl.txt'
            txt.write_text('장애인식개선 동화 공모전 안내: 별도 일정 추후 공지', encoding='utf-8')
            bad_dl_judge = lambda m, p, b: dict(
                notice=m, model='stub', tools=[],
                decision=dict(matched_id='장애인식개선-동화', action='prepare', reason='stub',
                              deadline='12월 30일 17시', email_needed=False, steps=['a']),
            )
            r2 = triage_into_inbox(folder, txt, portfolio_dir=self.portfolio_dir, judge=bad_dl_judge)
            self.assertEqual(r2['status'], 'plan')
            self.assertEqual(r2['deadline'], '')
            with self.assertRaises(ValueError):
                export_ics(folder, r2['seq'])

    def test_year_rollover_and_past_deadline_refused(self):
        from datetime import datetime
        ref = datetime(2026, 12, 10, 9, 0)
        dt = parse_korean_deadline('1월 5일 17시', ref=ref)
        self.assertEqual((dt.year, dt.month, dt.day, dt.hour, dt.minute), (2027, 1, 5, 17, 0))
        ics = build_ics('신년공모전', '1월 5일 17시', '점검', ref=ref).decode('utf-8')
        self.assertIn('DTSTART;TZID=Asia/Seoul:20270104T170000', ics)
        with self.assertRaises(ValueError):
            build_ics('지난공모전', '2026년 5월 8일 17시', '점검', ref=ref)

    def test_forwarded_and_reformatted_duplicate_preserves_progress(self):
        from progress_steps import toggle
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            Intake(folder, portfolio_dir=self.portfolio_dir)
            calls = []
            def spy_judge(m, p, b):
                calls.append(m['filename'])
                return triage_demo._offline_preview(m, p, b)
            src = self.portfolio_dir / 'incoming/01_donghwa_bounce.eml'
            r1 = triage_into_inbox(folder, src, portfolio_dir=self.portfolio_dir, judge=spy_judge)
            self.assertEqual(r1['status'], 'plan')
            toggle(folder, r1['seq'], 0, 0)
            toggle(folder, r1['seq'], 1, 0)

            fwd = folder / 'FW_반송안내.eml'
            fwd.write_bytes(b'X-Forwarded-For: me@example.com\r\n' + src.read_bytes())
            r2 = triage_into_inbox(folder, fwd, portfolio_dir=self.portfolio_dir, judge=spy_judge)

            meta = parse_notice_file(src)
            txt = folder / '반송안내_복사.txt'
            txt.write_text(meta['subject'] + '\n' + meta['body'], encoding='utf-8')
            r3 = triage_into_inbox(folder, txt, portfolio_dir=self.portfolio_dir, judge=spy_judge)

            self.assertEqual(len(calls), 1)
            self.assertEqual((r2['status'], r3['status']), ('silent', 'silent'))
            # Original plan remains editable and keeps earlier 2 checks
            _, log = toggle(folder, r1['seq'], 2, 0)
            self.assertEqual(len(log), 3)

    def test_multiple_deadlines_block_auto_ics_even_when_verbatim(self):
        from progress_steps import export_ics
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            Intake(folder, portfolio_dir=self.portfolio_dir)
            html_file = self.portfolio_dir / 'incoming/02_aifactory_9326.html'
            stub = lambda m, p, b: dict(
                notice=m, model='stub', tools=[],
                decision=dict(matched_id='AIFactory-9326', action='prepare', reason='stub',
                              deadline='2026년 12월 14일 20시', email_needed=False, steps=['최종 제출']),
            )
            r = triage_into_inbox(folder, html_file, portfolio_dir=self.portfolio_dir, judge=stub)
            self.assertEqual(r['status'], 'plan')
            with self.assertRaises(ValueError):
                export_ics(folder, r['seq'])
            rendered = page(folder, 'tok')
            self.assertNotIn(f'name=export_ics value="{r["seq"]}"', rendered)
            self.assertIn('자동 일정 생성을 보류했습니다', rendered)

    def test_long_notice_correction_beyond_cutoff_not_deduped_and_warns(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            Intake(folder, portfolio_dir=self.portfolio_dir)
            base = '장애인식개선 동화 공모전 안내\n' + ('참가 안내 문구입니다. ' * 600)
            a = folder / 'long_a.txt'
            b = folder / 'long_b.txt'
            a.write_text(base + '\n제출 마감: 12월 18일 17시', encoding='utf-8')
            b.write_text(base + '\n[정정] 제출 마감: 12월 15일 12시로 단축', encoding='utf-8')
            calls = []
            def stub(m, p, bdir):
                calls.append(m['filename'])
                return dict(notice=m, model='stub', tools=[],
                            decision=dict(matched_id='장애인식개선-동화', action='prepare', reason='stub',
                                          deadline='', email_needed=False, steps=['확인']))
            r1 = triage_into_inbox(folder, a, portfolio_dir=self.portfolio_dir, judge=stub)
            r2 = triage_into_inbox(folder, b, portfolio_dir=self.portfolio_dir, judge=stub)
            self.assertEqual(len(calls), 2)
            self.assertEqual((r1['status'], r2['status']), ('plan', 'plan'))
            self.assertTrue(r2.get('truncated'))
            rendered = page(folder, 'tok')
            self.assertIn('6,000자를 넘어', rendered)

    def test_truncated_notice_blocks_ics_button_and_export(self):
        from progress_steps import export_ics
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            Intake(folder, portfolio_dir=self.portfolio_dir)
            long_file = folder / 'long_shortened.txt'
            long_file.write_text(
                '장애인식개선 동화 공모전 안내\n제출 마감: 2027년 5월 20일 17시\n'
                + ('상세 안내 문구입니다. ' * 600)
                + '\n[정정] 위 5월 20일 마감은 취소하고 2027년 5월 15일 12시로 단축합니다.',
                encoding='utf-8',
            )
            stub = lambda m, p, b: dict(
                notice=m, model='stub', tools=[],
                decision=dict(matched_id='장애인식개선-동화', action='prepare', reason='stub',
                              deadline='2027년 5월 20일 17시', email_needed=False, steps=['확인']),
            )
            r = triage_into_inbox(folder, long_file, portfolio_dir=self.portfolio_dir, judge=stub)
            self.assertEqual(r['status'], 'plan')
            self.assertTrue(r.get('truncated'))
            rendered = page(folder, 'tok')
            self.assertNotIn(f'name=export_ics value="{r["seq"]}"', rendered)
            self.assertIn('자동 일정 생성을 보류했습니다', rendered)
            with self.assertRaises(ValueError):
                export_ics(folder, r['seq'])

            # Short single-deadline notice still exports .ics normally
            short_file = folder / 'short_ok.txt'
            short_file.write_text('장애인식개선 동화 공모전 안내\n제출 마감: 2027년 5월 20일 17시', encoding='utf-8')
            r_ok = triage_into_inbox(folder, short_file, portfolio_dir=self.portfolio_dir, judge=stub)
            ics = export_ics(folder, r_ok['seq']).decode('utf-8')
            self.assertIn('DTSTART;TZID=Asia/Seoul:20270519T170000', ics)
