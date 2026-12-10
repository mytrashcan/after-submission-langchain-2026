"""Multi-step raw-file triage demo (.eml / .html drop -> match -> folder check -> .eml & .ics).

Offline replay by default (no API key required). Pass --live to call Deep Agents and record traces.
"""
import json, shutil, sys, tempfile, webbrowser
from pathlib import Path
from desk import server
from intake_agent import ROOT, assess_file, inspect_local_folder, triage_into_inbox
from watch import Intake

PORTFOLIO = ROOT / 'examples/portfolio'
TRACES = ROOT / 'examples/triage'


def _offline_preview(notice_meta, portfolio, base_dir):
    """Fallback deterministic preview when recorded live traces have not been generated yet."""
    text = (notice_meta.get('subject', '') + '\n' + notice_meta.get('body', ''))
    log = [
        dict(tool='read_incoming_file', result=notice_meta),
        dict(tool='list_my_submissions', result=[{k: v for k, v in s.items() if k != 'folder'} for s in portfolio]),
    ]
    matched = None
    for s in portfolio:
        if s['id'] == '장애인식개선-동화' and '장애인식개선' in text:
            matched = s; break
        if s['id'] == 'AIFactory-9326' and '9326' in text:
            matched = s; break
    if not matched:
        dec = dict(
            matched_id='none', action='silent',
            reason='내 접수 이력(3건)과 일치하는 공모전이 없어 알림을 생략했습니다.',
            deadline='', email_needed=False, steps=[],
        )
        log.append(dict(tool='decide', result=dec))
        return dict(notice=notice_meta, model='오프라인 예비 재생 · 모델 미호출', tools=log, decision=dec)
    inspected = inspect_local_folder(matched, base_dir)
    log.append(dict(tool='inspect_submission_folder', args=dict(submission_id=matched['id']), result=inspected))
    missing = inspected.get('missing_expected', [])
    if matched['id'] == '장애인식개선-동화':
        dec = dict(
            matched_id=matched['id'], action='prepare',
            reason=f"용량 초과 반송 재접수 대상이며, 로컬 폴더 점검 결과 누락 의심 항목({', '.join(missing)})이 확인됐습니다.",
            deadline='2026년 5월 8일 17시', email_needed=True,
            steps=[
                f"로컬 폴더에 없는 항목 보완: {', '.join(missing)}" if missing else '필수 제출물 5종 확인',
                '반송 통지 스캔본에 발송 시각·수신 주소·실패 원인이 보이는지 확인',
                '전자책 PDF 용량을 줄인 뒤 2026년 5월 8일 17시 전 공식 이메일로 재발송',
            ],
        )
    else:
        dec = dict(
            matched_id=matched['id'], action='prepare',
            reason=f"AIFactory 9326 마감 안내와 일치하며, 로컬 폴더 점검 결과 누락 의심 항목({', '.join(missing)})이 확인됐습니다.",
            deadline='2026년 12월 21일 20시', email_needed=False,
            steps=[
                f"로컬 폴더에 없는 필수 파일 추가: {', '.join(missing)}" if missing else '필수 제출물 3종 확인',
                '2026년 12월 14일 20시 전 AIFactory 등록 팀명 확인',
                '2026년 12월 21일 20시 전 최종 제출물 3종 업로드',
            ],
        )
    log.append(dict(tool='decide', result=dec))
    return dict(notice=notice_meta, model='오프라인 예비 재생 · 모델 미호출', tools=log, decision=dec)


def setup(folder: Path, live: bool = False):
    Intake(folder, portfolio_dir=PORTFOLIO)
    incoming = sorted((PORTFOLIO / 'incoming').iterdir())
    TRACES.mkdir(parents=True, exist_ok=True)
    for path in incoming:
        trace_path = TRACES / (path.stem + '.json')
        def judge(notice_meta, portfolio, base_dir, _tp=trace_path):
            if live:
                res = assess_file(notice_meta, portfolio, base_dir)
                _tp.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding='utf8')
                return res
            if _tp.is_file():
                saved = json.loads(_tp.read_text(encoding='utf8'))
                if saved['notice']['sha256'] == notice_meta['sha256']:
                    return saved
            return _offline_preview(notice_meta, portfolio, base_dir)
        row = triage_into_inbox(folder, path, portfolio_dir=PORTFOLIO, judge=judge)
        print(path.name, row['status'], row['input']['receipt']['id'], flush=True)
    srv = server(folder)
    srv.practice = not live
    return srv


if __name__ == '__main__':
    live = '--live' in sys.argv
    with tempfile.TemporaryDirectory() as td:
        if live:
            srv = setup(Path(td), live=True)
            srv.server_close()
            print('Recorded live multi-step Deep Agents traces to', TRACES)
        else:
            with setup(Path(td), live=False) as srv:
                url = 'http://' + srv.host + '/'
                print(url, 'Multi-step raw-file triage replay. Ctrl+C to stop.', flush=True)
                webbrowser.open(url)
                try:
                    srv.serve_forever()
                except KeyboardInterrupt:
                    pass
