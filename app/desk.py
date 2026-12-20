"""Local-only review desk. No email transport."""
import json,secrets,webbrowser,sys,sqlite3,time,os
from html import escape as h
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import parse_qs
from review import Ledger,FILE_ALERTS
import progress_steps as steps
ROOT=Path(__file__).resolve().parent
def saved_profiles(folder):
    profiles={'general':{},'consent':{}}
    db=sqlite3.connect(folder/'review.db')
    try:
        for official,raw in db.execute('SELECT official,record FROM events ORDER BY seq DESC'):
            r=json.loads(raw)
            if r.get('general'):
                if not r.get('closes_hold'):continue
                e=r['event']
                profiles['general'].setdefault(e['id'],dict(receipt=e['id'],profile=e['profile'],revision=e['revision']+1))
            elif official:
                d=r['input'];rec=d['receipt']
                profiles['consent'].setdefault(rec['id'],dict(receipt=rec['id'],kind=rec['type'],role=rec.get('role',''),version=rec['form'],revision=d['revision']+1))
    finally:db.close()
    return profiles

def selector(items):
    if not items:return ''
    options=''.join(f'<option value="{h(json.dumps(fields,ensure_ascii=False))}">{h(name)}</option>' for name,fields in items.items())
    return f'<label>이전 접수 정보 불러오기<select class=remember><option value="">새로 입력</option>{options}</select></label><small>최근 기록을 채웁니다. 공지 차수와 현재 상황을 확인하고 출처를 다시 선택하세요.</small>'

def intake_form(token,profiles):
    return f"""<style>.fields{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:18px 0}}
    input,select,textarea{{display:block;width:100%;padding:10px 12px;border:1px solid #D6D3CB;border-radius:8px;background:#FFFFFF;color:#141413;font:inherit}}
    input:focus,select:focus,textarea:focus{{outline:2px solid #C84B24;border-color:#C84B24}}
    textarea{{margin:8px 0;min-height:140px}}label{{font-weight:700;font-size:14.5px;color:#292524}}</style>
    <details><summary>공지 원문 붙여 넣기</summary><form method=post>
    <input type=hidden name=key value="{token}"><input type=hidden name=add value=1>
    {selector(profiles['consent'])}
    <div class=fields>
    <label>가명 접수번호<input required name=receipt maxlength=60 placeholder="예시 A-17"></label>
    <label>공지 차수<input type=number required min=1 max=99999 name=revision value=1></label>
    <label>참가 유형<select name=kind><option>개인</option><option>팀</option></select></label>
    <label>팀 내 역할<select name=role><option value="">해당 없음 또는 모름</option><option>대표</option><option>팀원</option></select></label>
    <label>이미 낸 동의서<select name=version><option value=v1>이전 양식 v1</option><option value=v2>새 양식 v2</option></select></label>
    <label>출처<select name=source><option>미확인</option><option>공식</option></select></label></div>
    <label>공지 원문<textarea required name=notice maxlength=4000 placeholder="이름과 연락처를 지우고, 공지에 나온 내 접수번호도 같은 가명으로 바꾸세요."></textarea></label>
    <p>같은 대회의 후속 공지는 같은 가명과 더 큰 차수를 사용하세요. 다른 대회에는 새 가명을 사용하세요.</p>
    <p>입력은 이 PC에 저장됩니다. 판단이 필요하면 공지와 접수 정보가 설정한 모델 제공자(Command Code 또는 OpenAI)로 전송되고 비용이 발생할 수 있습니다.</p>
    <button>공지를 등록하고 판단 요청</button></form></details>
    <details><summary>영상·신청서 등 일반 공지와 내 상황 비교</summary><form method=post>
    <input type=hidden name=key value="{token}"><input type=hidden name=add value=general>
    {selector(profiles['general'])}
    <div class=fields><label>대회 별칭<input required name=receipt maxlength=60></label>
    <label>공지 차수<input type=number required min=1 max=99999 name=revision value=1></label>
    <label>출처<select name=source><option>미확인</option><option>공식</option></select></label></div>
    <label>공지 내용<textarea required name=notice maxlength=4000></textarea></label>
    <label>이미 한 일과 원하는 것<textarea required name=profile maxlength=900 placeholder="예를 들어 영상 접수를 마쳤고, 자막을 고친 파일로 교체하고 싶습니다."></textarea></label>
    <p>현재 상황을 기준으로 다음 할 일을 정리합니다. 동의서 메일과 별도로 관리합니다. 개인정보를 지워 주세요. 판단에 필요한 입력은 설정한 모델 제공자(Command Code 또는 OpenAI)로 전송되며 비용이 발생할 수 있습니다.</p>
    <button>내게 필요한 일 확인</button></form></details>"""

def queue_notice(folder,fields):
    pick=lambda k:fields[k][0].strip()
    event=dict(revision=int(pick('revision')),notice=pick('notice'),source=pick('source'))
    if fields['add'][0]=='general':
        from datetime import datetime,timezone,timedelta
        event.update(mode='general',id=pick('receipt'),profile=pick('profile'),date=datetime.now(timezone(timedelta(hours=9))).date().isoformat())
        if not 0<len(event['profile'])<=900:raise ValueError('profile')
    else:
        rec=dict(id=pick('receipt'),type=pick('kind'),form=pick('version'))
        role=fields.get('role',[''])[0]
        if rec['type']=='팀' and role in ('대표','팀원'):rec['role']=role
        if rec['type'] not in ('개인','팀') or rec['form'] not in ('v1','v2'):raise ValueError('receipt')
        event['receipt']=rec
    if not (0<len(pick('receipt'))<=60 and 0<len(event['notice'])<=4000 and 1<=event['revision']<=99999
            and event['source'] in ('공식','미확인')):
        raise ValueError('Invalid notice')
    path=folder/'incoming'/f'{time.time_ns()}-{secrets.token_hex(5)}.notice.json'
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(event,ensure_ascii=False),encoding='utf8')
    os.replace(temp,path)
labels=dict(pending='검토 대기',approved='모의 승인',rejected='거절',cancelled='철회',silent='알림 생략',hold='확인 보류')
labels['exported']='메일 파일 생성'
labels['plan']='할 일 준비'
labels['done']='직접 완료'
labels['acknowledged']='이전 파일 주의 안내 확인'
def file_alert(i,receipt,n,token):
    return f'''<section class="obsolete" aria-label="이전 파일 주의">
    <small>{h(receipt)} · 초안 {i} · 파일 생성 {n}회</small>
    <h2>이전 메일을 보내지 마세요</h2>
    <p><b>draft-{i}.eml</b>의 승인이 취소됐습니다. 저장했다면 이름을 바꾼 사본과 메일 앱에 옮긴 초안도 함께 확인해 폐기하세요.</p>
    <form method=post><input type=hidden name=key value="{token}"><button name=ack value="{i}">안내를 확인했습니다</button></form>
    <small>확인 이력만 남습니다. 앱은 파일을 삭제하거나 보낸 메일을 회수할 수 없습니다.</small></section>'''

def page(folder,token,watching=False):
    db=sqlite3.connect(folder/'review.db')
    if (folder/'trace.json').exists():
        data=json.loads((folder/'trace.json').read_text(encoding='utf8'))
    else:
        data=dict(mode='로컬 공지 파일',rows=[dict(json.loads(x),seq=seq) for seq,x in db.execute('SELECT seq,record FROM events ORDER BY seq DESC')])
    states=dict(db.execute('select id,state from drafts'))
    locks=dict(db.execute('SELECT receipt,revision FROM checking')) if db.execute("SELECT 1 FROM sqlite_master WHERE name='checking'").fetchone() else {}
    pending=steps.pending(db)
    checks=steps.history(db)
    plan_exports=steps.export_history(db)
    warnings="".join(file_alert(*row,token) for row in db.execute(FILE_ALERTS))
    for key,(_,revision,_) in pending.items():
        warnings+=f'<section class=obsolete><b>{h(key.removeprefix("general/"))} · {revision}차 검토 중</b><p>기존 준비표의 변경과 완료 기록을 잠시 막았습니다. 처리에 실패했다면 같은 차수와 원문으로 다시 요청하거나 더 최신 공지를 등록하세요.</p></section>'
    superseded_exports=[]
    seen_closed=set()
    for r in data['rows']:
        if not r.get('general'):continue
        sc=(True,r['input']['receipt']['id'])
        if r.get('status')=='plan' and sc in seen_closed and plan_exports.get(r.get('seq')):
            superseded_exports.append((r['seq'],r['input']['receipt']['id'],len(plan_exports[r['seq']])))
        if r.get('closes_hold') and r.get('status')!='done':seen_closed.add(sc)
    for seq_ex,rid_ex,cnt_ex in superseded_exports:
        warnings+=f'<section class=obsolete><small>{h(rid_ex)} · 준비 메일 {seq_ex} · 파일 생성 {cnt_ex}회</small><h2>이전 준비 메일(plan-{seq_ex}.eml)을 바로 보내지 마세요</h2><p>후속 공지(보류·변경·종료)로 이전 준비표가 닫혔습니다. 이미 저장한 사본이 있다면 최신 공지를 다시 확인하거나 폐기하세요.</p></section>'
    history=list(db.execute('select draft,action,at from history order by seq desc'))
    db.close()
    resolved_setup={r.get('notice_sha256') for r in data['rows'] if r.get('triage') and not r.get('retryable') and r.get('notice_sha256')}
    cards=[];closed=set();downloads=[];plans=0;finished=set()
    for r in data['rows']:
        i=r.get('review_id')
        s=states.get(i,r['status'])
        d=r['input']; rec=d['receipt']
        scope=(bool(r.get('general')),rec['id'])
        if s=='hold' and r.get('retryable') and r.get('notice_sha256') in resolved_setup:
            s='silent'
            summary_label='설정 후 재처리 완료'
        elif s in ('hold','plan') and scope in closed:
            s='silent'
            summary_label='사용자가 완료' if r.get('seq') in finished else '후속 판단으로 종료'
        else: summary_label=labels[s]
        if r.get('completed_seq'):finished.add(r['completed_seq'])
        if r.get('closes_hold'): closed.add(scope)
        evidence=f"<details><summary>공지 원문과 접수 정보</summary><p>{h(d['source'])} · {h(d['notice'])}</p><p>접수 유형 {h(rec['type'])} / 제출 양식 {h(rec['form'])}</p></details>"
        body=''
        if r.get('general'):
            evidence=f"<details><summary>공지와 내 상황</summary><p>{h(d['notice'])}</p><p>{h(r['event']['profile'])}</p></details>"
            body='<ol>'+''.join('<li>'+h(x)+'</li>' for x in r['steps'])+'</ol>'
            locked='general/'+rec['id'] in pending
            if locked and s=='plan':summary_label='재검토 중 · 읽기 전용'
            if r['status']=='plan' and r['steps']:
                body=steps.panel(r['seq'],r['steps'],checks.get(r['seq'],[]),token,s=='plan' and not locked,plan_exports.get(r['seq'],[]))
            if r['status']=='hold' and r['steps']:
                body='<p><b>아직 제출하지 마세요.</b> 위 사유에서 빠진 사실을 확인한 뒤 다시 판단하세요.</p><details class=conditional><summary>조건이 맞을 때만 참고할 모델 제안</summary>'+body+'</details>'
            if watching and not locked and s=='hold' and r.get('trace') and r.get('closes_hold'):
                e=r['event']
                preset=dict(receipt=e['id'],revision=e['revision'],notice=e['notice'],profile=e['profile'])
                body+=f'<button type=button class=resume data-event="{h(json.dumps(preset,ensure_ascii=False))}">확인한 사실을 추가해 다시 판단하기</button><p>같은 공지를 입력란에 불러옵니다. 출처를 다시 선택하고 현재 상황을 수정한 뒤 요청하세요.</p>'
            if s=='plan':plans+=1
            if s=='plan' and not locked and steps.needs_email(r):
                body+=f"""<form method=post style="display:inline-block;margin-right:8px"><input type=hidden name=key value="{token}"><button name=export_plan value="{r['seq']}">제출 메일 초안 저장 (.eml)</button></form>"""
            if s=='plan' and not locked and r.get('deadline'):
                from datetime import datetime
                from intake_agent import deadline_in_notice,has_multiple_deadlines,parse_korean_deadline,parse_notice_date
                notice_text=r['event'].get('notice','')
                if r.get('truncated'):
                    pass
                elif has_multiple_deadlines(notice_text):
                    body+='<p><small>공지에 마감 시각이 여러 개 있어 자동 일정 생성을 보류했습니다. 원문에서 해당 기한을 직접 선택해 등록하세요.</small></p>'
                else:
                    ref=parse_notice_date(r['event'].get('notice_date','')) or parse_notice_date(r['event'].get('date',''))
                    dt=parse_korean_deadline(r['deadline'],ref=ref) if deadline_in_notice(r['deadline'],notice_text) else None
                    if dt and (ref is None or dt>ref):
                        body+=f"""<form method=post style="display:inline-block"><input type=hidden name=key value="{token}"><button class=alt name=export_ics value="{r['seq']}">마감 일정 저장 (.ics)</button></form>"""
                        if dt<=datetime.now():
                            body+='<p><small>※ 추출된 마감 시각은 현재 시각 기준으로 이미 지났습니다(과거 공지 재생).</small></p>'
            if r.get('truncated'):
                body+='<p><small>※ 공지 본문이 6,000자를 넘어 앞부분만 확인했으며 자동 일정 생성을 보류했습니다. 뒷부분의 정정·예외 조항과 최종 기한은 원문 파일에서 직접 확인하세요.</small></p>'
            if s=='plan' and not locked and (steps.needs_email(r) or r.get('deadline')):
                body+='<p><small>수신처와 첨부는 비어 있으며 자동 발송·외부 일정 등록은 없습니다.</small></p>'
            if r.get('triage') and r.get('tools'):
                tool_names=' → '.join(t.get('tool','') for t in r['tools'])
                body+=f"<details><summary>다단계 도구 호출 기록 ({len(r['tools'])}단계 · {h(tool_names)})</summary><pre>{h(json.dumps(r['tools'],ensure_ascii=False,indent=2))}</pre></details>"
            if s=='plan' and not locked:
                body+=f"""<details><summary>처리를 마쳤다면 결과 기록하기</summary>
                <form method=post><input type=hidden name=key value="{token}">
                <label>다음 공지에서 참고할 현재 상황<textarea name=updated required maxlength=900 placeholder="예시 · 수정본 접수 확인까지 마쳤고 추가 변경 계획은 없습니다."></textarea></label>
                <p>이 기기에 저장합니다. 다음 공지에 불러와 사용할 때 모델로 전송될 수 있습니다.</p>
                <button name=finish value="{r['seq']}">완료 기록</button></form></details>"""
            if s=='done':body+=f"<small>{h(r['finished_at'])} UTC · 원래 판단 기록 {r['completed_seq']}번</small>"
        if i:
            body=f"<pre>{h(r['review_copy'])}</pre>"
            if rec['id'] in locks and s in ('approved','pending'):
                summary_label='재검토 중'
                body=f"<p>{locks[rec['id']]}차 공지를 확인할 때까지 이전 초안의 승인과 저장을 중지했습니다. 처리 실패 시 같은 공지를 다시 입력하거나 더 최신 공지를 등록하세요.</p>"
                if s=='pending':
                    body+=f'<form method=post><input type=hidden name=key value="{token}"><input type=hidden name=id value="{i}"><button class=alt name=choice value=rejected>거절</button></form>'
                else:downloads.append('<section>'+body+'</section>')
            elif s=='approved':
                downloads.append(f"""<section class=download><b>{h(rec['id'])} · 승인한 초안</b>
                <p>제목과 본문을 담은 메일 파일입니다. 수신처와 첨부는 비어 있습니다. 보내기 전에 최신 공지를 확인하세요.</p>
                <form method=post><input type=hidden name=key value="{token}"><button name=export value="{i}">메일 초안 저장 (.eml)</button></form>
                <small>철회 후에는 새로 저장할 수 없습니다. 이미 내려받은 파일은 직접 폐기하세요.</small></section>""")
            if s=='pending' and rec['id'] not in locks:
                body+=f"""<form method=post><input type=hidden name=key value="{token}"><input type=hidden name=id value="{i}">
                <p>서명과 첨부 여부는 직접 확인하세요. 승인은 이 기기에만 기록됩니다.</p>
                <button name=choice value=approved>모의 승인</button> <button class=alt name=choice value=rejected>거절</button></form>"""
        summary='접수본과 공지를 대조해 보완 메일을 준비했습니다.' if i else r['reason']
        detail=f"<details><summary>판단 당시 근거</summary><p>{h(r['reason'])}</p></details>" if i else ''
        kind='solo' if rec['type']=='개인' else 'team'
        prior=d.get('previous_unresolved_notice')
        follow=f"<p>이전 보류 사유 · {h(prior)}</p>" if prior else ''
        cards.append((s in ('pending','hold','plan'),f"<article><small>{h(rec['id'])} · <mark class='{kind}'>{h(rec['type'])}</mark> · {h(rec['form'])}</small><strong>{summary_label}</strong><h2>{h(r['name'])}</h2><p>{h(summary)}</p>{follow}{evidence}{detail}{body}</article>"))
    cards.sort(key=lambda c:'<form ' not in c[1])
    count=sum(p for p,_ in cards)
    events=''.join(f'<p>초안 {i} · {labels[s]} · {t} UTC</p>' for i,s,t in history)
    return f"""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>접수 이후 | 검토함</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#FAF9F6;color:#141413;font:16px/1.65 'Noto Sans KR','Malgun Gothic',sans-serif;word-break:keep-all;overflow-wrap:anywhere}}main{{max-width:940px;margin:auto;padding:28px 24px}}header{{background:#111214;color:#F5F4F0;padding:28px 32px;border-radius:16px;border:1px solid #292A2E}}header small{{color:#F28B66}}h1{{font-size:32px;letter-spacing:-0.03em;margin:8px 0 6px;color:#FFFFFF}}h2{{font-size:20px;letter-spacing:-0.02em;color:#141413;margin:6px 0 10px}}article,section{{padding:22px 24px;margin:16px 0;background:#FFFFFF;border:1px solid #E4E1D8;border-radius:14px;box-shadow:0 2px 8px rgba(20,20,19,0.03)}}small{{color:#78716C}}strong{{float:right;background:#F4F2EC;color:#141413;border:1px solid #E4E1D8;padding:2px 11px;border-radius:99px;font-size:13px}}summary,button{{cursor:pointer}}summary{{color:#C84B24;font-weight:700}}pre{{white-space:pre-wrap;background:#FAF9F6;border:1px solid #E4E1D8;border-left:3px solid #C84B24;border-radius:8px;font:14.5px/1.65 Consolas,'Noto Sans KR',monospace;padding:15px 16px;color:#292524}}button{{background:#C84B24;color:#FFFFFF;border:1px solid #C84B24;border-radius:8px;padding:11px 22px;font:700 15px 'Noto Sans KR','Malgun Gothic',sans-serif}}button:hover{{background:#A83D1C;border-color:#A83D1C}}.alt{{color:#292524;background:#FFFFFF;border-color:#D6D3CB}}.alt:hover{{background:#F4F2EC;border-color:#A8A29E}}@media(max-width:550px){{main{{padding:12px}}article,header{{padding:16px}}}}</style>
<style>.tasks button{{width:100%;text-align:left;line-height:1.55;padding:12px 14px;background:#FFFFFF;color:#141413;border:1px solid #D6D3CB;margin:6px 0;overflow-wrap:anywhere;font-weight:500}}.tasks button:hover{{background:#FAF9F6;border-color:#A8A29E}}.tasks button[aria-pressed=true]{{background:#DCFCE7;color:#166534;border-color:#86EFAC;font-weight:700}}.tasks button:focus-visible{{outline:3px solid #C84B24;outline-offset:2px}}.tasks [role=status]{{color:#57534E;font-size:14px}}.resume{{margin-top:12px}}.conditional{{padding:10px 14px;background:#FEF3C7;border-radius:8px;border:1px solid #FDE68A}}.obsolete{{background:#FEF2F2;border:1.5px solid #DC2626}}.obsolete h2{{color:#991B1B;margin:6px 0}}.obsolete small{{display:block;margin-top:6px}}.download{{border-left:4px solid #166534}}mark{{padding:2px 8px;border-radius:99px;font-weight:700;font-size:13px}}.solo{{background:#F4F2EC;color:#141413;border:1px solid #E4E1D8}}.team{{background:#FFF7F4;color:#C84B24;border:1px solid #F3C6B6}}article{{overflow-wrap:anywhere}}summary{{padding:4px 0}}</style>
<main><header>접수 이후　 /　 개인 검토함<h1>검토 대기 {list(states.values()).count('pending')}건 · 확인 보류 {count-plans-list(states.values()).count('pending')}건</h1>{f'할 일 {plans}건 · ' if plans else ''}{h(data.get('model',data['mode']))} · 외부 발송 없음</header>{warnings}<!--controls-->
{''.join(x for p,x in cards if p)}{''.join(downloads)}<section><details><summary>처리 기록 {len(cards)-count}건</summary>{''.join(x for p,x in cards if not p)}</details></section>
<section><details><summary>승인 및 철회 이력</summary>{events}</details></section></main></html>"""

class Handler(BaseHTTPRequestHandler):
    def valid(self):
        return self.path=='/' and self.headers.get('Host')==self.server.host
    def do_GET(self):
        watching=getattr(self.server,'watching',False)
        if watching and self.headers.get('Host')==self.server.host:
            db=sqlite3.connect(self.server.folder/'review.db')
            version=db.execute('SELECT coalesce(max(seq),0) FROM events').fetchone()[0]
            history_seq=db.execute('SELECT coalesce(max(seq),0) FROM history').fetchone()[0]
            checking=db.execute('SELECT count(*) FROM checking').fetchone()[0]
            pending_ids=sorted(v[0] for v in steps.pending(db).values())
            db.close()
            if self.path=='/version':
                self.send_response(200);self.send_header('Cache-Control','no-store')
                self.send_header('Content-Type','application/json');self.end_headers()
                self.wfile.write(json.dumps(dict(version=version,pending=pending_ids,history=history_seq,checking=checking,status=getattr(getattr(self.server,'intake',None),'status','연결됨'))).encode());return
        if not self.valid(): return self.send_error(404)
        content=page(self.server.folder,self.server.token,watching).encode()
        if getattr(self.server,'practice',False):
            banner="""<section><b>연습 · 2026년 5월 6일 당시의 가상 참가자</b>
            <p>종료된 동화 공모전의 저장된 판단입니다. 실제 제출하지 마세요. 항목을 눌러 확인하고 새로고침해 보세요. 다시 누르면 취소됩니다.</p>
            <p>마지막에는 아래의 결과 기록을 열고 가상의 처리 결과를 적어 보세요. 이 연습은 모델을 호출하지 않으며 프로그램 종료 시 기록이 사라집니다.</p></section>"""
            content=content.replace(b'</header>',('</header>'+banner).encode()).replace('이 기기에 저장합니다. 다음 공지에 불러와 사용할 때 모델로 전송될 수 있습니다.'.encode(),'연습용 가상 결과만 입력하세요.'.encode())
        nonce=secrets.token_urlsafe(18)
        if b'class=step>' in content:
            content=content.replace(b'</main>',('<script nonce="'+nonce+'">'+steps.SCRIPT+'</script></main>').encode())
        if watching:
            banner=f"""<section><b>공지 폴더 확인 중</b><p>runs/inbox/incoming 폴더에 .notice.json 파일을 넣으면 이 화면이 갱신됩니다.</p>
            <small id=connection>연결됨 · 기록 {version}건</small>{intake_form(self.server.token,saved_profiles(self.server.folder))}<p id=changed hidden>새 결과가 있습니다. 입력을 마친 뒤 새로고침하세요.</p></section>
            <script nonce="{nonce}">document.querySelectorAll('.remember').forEach(select=>select.onchange=()=>{{
              const form=select.form,value=select.value;
              if(form.elements.notice.value && !confirm('입력 중인 공지를 지우고 접수 정보를 바꿀까요?')){{select.value=select.dataset.previous||'';return}}
              form.reset();select.value=value;select.dataset.previous=value;
              if(value)for(const [k,v] of Object.entries(JSON.parse(value)))form.elements.namedItem(k).value=v;
            }});
            document.addEventListener('DOMContentLoaded',()=>document.querySelectorAll('.resume').forEach(button=>button.onclick=()=>{{
              const form=document.querySelector('input[name=add][value=general]').form;
              if((form.elements.notice.value || form.elements.profile.value || form.elements.receipt.value) &&
                 !confirm('입력 중인 일반 공지를 이 보류 건으로 바꿀까요?'))return;
              form.reset();
              for(const [k,v] of Object.entries(JSON.parse(button.dataset.event)))form.elements.namedItem(k).value=v;
              form.elements.source.value='미확인';
              form.closest('details').open=true;
              const field=form.elements.profile;
              field.focus();field.setSelectionRange(field.value.length,field.value.length);
              field.scrollIntoView({{block:'center'}});
            }}));
            setInterval(async()=>{{
              try{{const r=await fetch('/version',{{cache:'no-store'}});
                if(!r.ok)throw Error();
                const info=await r.json();
                document.querySelector('#connection').textContent=info.status+' · 기록 '+info.version+'건';
                if(info.version!=={version} || info.checking!=={checking} || info.history!=={history_seq} || JSON.stringify(info.pending)!==JSON.stringify({json.dumps(pending_ids)})){{
                    if(document.querySelector('details[open] textarea'))document.querySelector('#changed').hidden=false;
                    else location.reload();
                }}
              }}catch{{document.querySelector('#connection').textContent='연결이 끊겼습니다. 감시 창을 확인하세요.'}}
            }},2000)</script>"""
            content=content.replace(b'<!--controls-->',banner.encode())
        if hasattr(self.server,'advance'):
            i=self.server.position
            labels=['대상 명단 발표 전','대상 명단 도착','같은 공지 재수신','다른 접수번호와 비교','보완 요청 철회','이전 공지 재수신']
            db=sqlite3.connect(self.server.folder/'review.db')
            latest=json.loads(db.execute('SELECT record FROM events ORDER BY seq DESC LIMIT 1').fetchone()[0])
            db.close()
            explanations=[
                '대상 명단이 없어 보류했습니다. 다음 공지를 열어 내 번호가 있는지 확인하세요.',
                'A-17이 명단에 있습니다. 아래에서 메일을 검토하고 모의 승인하면 철회 경로를 확인할 수 있습니다.',
                '원문과 접수 정보가 같아 새 초안을 만들지 않았습니다.',
                '이번에는 같은 공지를 받은 B-31입니다. 명단에 없어 알리지 않았습니다.',
                '보완 의무가 철회됐습니다. A-17의 초안은 더 이상 승인하거나 저장할 수 없습니다.',
                '뒤늦게 도착한 2차 공지를 무시했습니다. 아래 이력에서 초안이 닫힌 상태를 확인하세요.'
            ]
            origin='저장된 모델 판단 재생' if latest['proposal'] else '앱이 직접 처리 · 모델 호출 없음'
            if self.server.rejected:explanations[i]='거절한 초안은 승인하거나 파일로 저장할 수 없습니다.'
            nav=f'<section><small>{origin}</small><h2>기록 재생 {i+1}/6 · {labels[i]}</h2><p>{explanations[i]}</p>'
            nav+=f"<details><summary>이번 사건의 입력과 처리 근거</summary><p>{h(latest['input']['notice'])}</p><p>{h(latest['reason'])}</p><small>examples/story-{i+1}.json</small></details>"
            if self.server.rejected:nav+='<p>거절을 기록하고 이 재생을 마쳤습니다. 철회 경로는 Replay.cmd를 다시 열어 확인하세요.</p>'
            elif i<5:nav+=f'<form method=post><input type=hidden name=key value="{self.server.token}"><button name=next value="{i}">다음 공지 보기</button></form>'
            content=content.replace(b'</header>',('</header>'+nav+'</section>').encode())
        self.send_response(200)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers();self.wfile.write(content)
    def do_POST(self):
        if not self.valid() or self.headers.get('Origin')!='http://'+self.server.host:return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<65536:return self.send_error(400)
            fields=parse_qs(self.rfile.read(n).decode())
            if not secrets.compare_digest(fields['key'][0],self.server.token):return self.send_error(403)
            if 'step' in fields:
                seq=int(fields['task'][0])
                items,log=steps.toggle(self.server.folder,seq,int(fields['step'][0]),int(fields['version'][0]))
                if fields.get('fragment')==['1']:
                    db_ex=sqlite3.connect(self.server.folder/'review.db')
                    try:ex_log=steps.export_history(db_ex).get(seq,[])
                    finally:db_ex.close()
                    payload=steps.panel(seq,items,log,self.server.token,True,ex_log).encode()
                    self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8')
                    self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(payload);return
                self.send_response(303);self.send_header('Location',f'/#task-{seq}');self.end_headers();return
            if 'export_plan' in fields:
                seq=int(fields['export_plan'][0])
                payload=steps.export_draft(self.server.folder,seq)
                self.send_response(200)
                self.send_header('Content-Type','message/rfc822')
                self.send_header('Content-Disposition',f'attachment; filename="plan-{seq}.eml"')
                self.send_header('Cache-Control','no-store')
                self.send_header('Content-Length',str(len(payload)))
                self.end_headers();self.wfile.write(payload);return
            if 'export_ics' in fields:
                seq=int(fields['export_ics'][0])
                payload=steps.export_ics(self.server.folder,seq)
                self.send_response(200)
                self.send_header('Content-Type','text/calendar; charset=utf-8')
                self.send_header('Content-Disposition',f'attachment; filename="deadline-{seq}.ics"')
                self.send_header('Cache-Control','no-store')
                self.send_header('Content-Length',str(len(payload)))
                self.end_headers();self.wfile.write(payload);return
            if 'finish' in fields:
                from general import finish
                finish(self.server.folder,int(fields['finish'][0]),fields['updated'][0])
                self.send_response(303);self.send_header('Location','/');self.end_headers();return
            if 'add' in fields and getattr(self.server,'watching',False):
                queue_notice(self.server.folder,fields)
                if hasattr(self.server,'intake'):self.server.intake.status='공지를 등록했습니다. 순서대로 처리합니다.'
                self.send_response(303);self.send_header('Location','/');self.end_headers();return
            if 'next' in fields and hasattr(self.server,'advance'):
                if self.server.rejected or int(fields['next'][0])!=self.server.position or self.server.position>=5:return self.send_error(409)
                self.server.advance()
                self.send_response(303);self.send_header('Location','/');self.end_headers();return
            db=Ledger(self.server.folder/'review.db')
            try:
                if 'export' in fields:
                    i=int(fields['export'][0])
                    payload=db.export(i)
                    self.send_response(200)
                    self.send_header('Content-Type','message/rfc822')
                    self.send_header('Content-Disposition',f'attachment; filename="draft-{i}.eml"')
                    self.send_header('Cache-Control','no-store')
                    self.send_header('Content-Length',str(len(payload)))
                    self.end_headers();self.wfile.write(payload);return
                if 'ack' in fields:
                    db.acknowledge(int(fields['ack'][0]))
                    self.send_response(303);self.send_header('Location','/');self.end_headers();return
                db.choose(int(fields['id'][0]),fields['choice'][0])
            finally: db.close()
            if hasattr(self.server,'advance') and fields['choice'][0]=='rejected':self.server.rejected=True
        except (KeyError,ValueError):
            message=('<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'
                     '<title>검토함 확인</title><main><h1>요청을 처리하지 못했습니다</h1>'
                     '<p>입력값이 잘못됐거나 공지 또는 초안 상태가 바뀌었을 수 있습니다.</p>'
                     '<a href="/">검토함에서 최신 상태 확인하기</a></main></html>').encode()
            self.send_response(409)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.end_headers();self.wfile.write(message);return
        self.send_response(303);self.send_header('Location','/');self.end_headers()

def server(folder,port=0):
    srv=HTTPServer(('127.0.0.1',port),Handler)
    srv.host='127.0.0.1:'+str(srv.server_port)
    srv.folder=folder;srv.token=secrets.token_hex(24)
    return srv
if __name__=='__main__':
    paths=sorted(p.parent for p in (ROOT/'runs').glob('*/trace.json') if (p.parent/'review.db').exists())
    if not paths: raise SystemExit('Run demo.py first')
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else paths[-1]
    with server(folder) as srv:
        url='http://'+srv.host+'/'
        print(url,folder,flush=True)
        webbrowser.open(url)
        srv.serve_forever()

