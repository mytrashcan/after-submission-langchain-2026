"""Local per-step history. Checking a step never submits or closes a task."""
import json,sqlite3
from email.message import EmailMessage
from email.policy import SMTP
from html import escape as h

EMAIL_KEYWORDS=('메일','전자우편','이메일','email')

def needs_email(row):
    if row.get('triage') and row.get('email_needed'):return True
    text=(row.get('event',{}).get('notice','')+' '+' '.join(row.get('steps',[]))).lower()
    return any(k in text for k in EMAIL_KEYWORDS)

def export_ics(folder,seq):
    """Create a local RFC 5545 calendar reminder for an open task with a parseable deadline."""
    from intake_agent import build_ics,deadline_in_notice,has_multiple_deadlines,parse_notice_date
    db=sqlite3.connect(folder/'review.db')
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            _,row=active_plan(db,seq)
            if row.get('truncated'):
                raise ValueError('Notice truncated; select deadline manually')
            notice_text=row['event'].get('notice','')
            if has_multiple_deadlines(notice_text):
                raise ValueError('Multiple deadlines in notice; select deadline manually')
            raw_dl=row.get('deadline','')
            if raw_dl:
                if not deadline_in_notice(raw_dl,notice_text):raise ValueError('Deadline not found in notice text')
                deadline_text=raw_dl
            else:
                deadline_text=notice_text
            ref=parse_notice_date(row['event'].get('notice_date','')) or parse_notice_date(row['event'].get('date',''))
            return build_ics(row['event']['id'],deadline_text,row.get('reason',''),ref=ref)
    finally:db.close()

def export_history(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='plan_exports'").fetchone():return {}
    groups={}
    for seq,at in db.execute('SELECT task,at FROM plan_exports ORDER BY id'):
        groups.setdefault(seq,[]).append(at)
    return groups

def export_draft(folder,seq):
    """Create a clean, unsent RFC 5322 draft for an open email-based general notice plan.

    Internal checklist status and model reasoning stay in the local desk, not in the outgoing body.
    """
    db=sqlite3.connect(folder/'review.db')
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            _,row=active_plan(db,seq)
            if not needs_email(row):raise ValueError('Not an email submission notice')
            event=row['event']
            lines=[
                f"안녕하세요. {event['id']} 관련 제출 자료를 첨부하여 보내드립니다.",
                '',
                '공지 안내에 따라 확인한 서류를 함께 첨부합니다. 검토 부탁드립니다.',
                '감사합니다.',
                '',
                '--- [발송 전 직접 확인 후 이 아래 안내 문구를 삭제하세요] ---',
                '1) 수신처 이메일 주소는 공식 공지 원문에서 직접 입력하세요.',
                '2) 이 파일에는 첨부가 포함되어 있지 않습니다. 준비한 서류를 직접 첨부하세요.',
                '3) 서명, 접수번호, 최종 마감 시각을 공지 원문과 대조한 뒤 발송하세요.',
            ]
            msg=EmailMessage(policy=SMTP)
            msg['X-Unsent']='1'
            msg['Subject']=f"[제출] {event['id']}"
            msg.set_content('\n'.join(lines),charset='utf-8')
            payload=msg.as_bytes()
            db.execute('CREATE TABLE IF NOT EXISTS plan_exports(id INTEGER PRIMARY KEY,task INTEGER NOT NULL,at TEXT DEFAULT CURRENT_TIMESTAMP)')
            db.execute('INSERT INTO plan_exports(task) VALUES(?)',(seq,))
            return payload
    finally:db.close()

def pending(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='pending_plan'").fetchone():return {}
    return {key:(token,rev,notice) for key,token,rev,notice in db.execute('SELECT receipt,token,rev,notice FROM pending_plan')}

def active_plan(db,seq):
    found=db.execute('SELECT receipt,record FROM events WHERE seq=?',(seq,)).fetchone()
    if not found:raise ValueError('Unknown task')
    key,raw=found
    if key in pending(db):raise ValueError('Newer notice under review')
    row=json.loads(raw)
    if not row.get('general') or row['status']!='plan':raise ValueError('Not an open task')
    for newer, in db.execute('SELECT record FROM events WHERE receipt=? AND seq>?',(key,seq)):
        item=json.loads(newer)
        if item.get('general') and item.get('closes_hold'):raise ValueError('Superseded task')
    return key,row

def history(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='step_log'").fetchone():return {}
    groups={}
    for seq,version,idx,done,at in db.execute('SELECT task,id,idx,done,at FROM step_log ORDER BY id'):
        groups.setdefault(seq,[]).append((version,idx,done,at))
    return groups

def toggle(folder,seq,idx,version):
    db=sqlite3.connect(folder/'review.db')
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            _,row=active_plan(db,seq)
            if not 0<=idx<len(row['steps']):raise ValueError('Unknown step')
            db.execute("""CREATE TABLE IF NOT EXISTS step_log(
                id INTEGER PRIMARY KEY,task INTEGER NOT NULL,idx INTEGER NOT NULL,
                done INTEGER NOT NULL,at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            old=db.execute('SELECT id,done FROM step_log WHERE task=? AND idx=? ORDER BY id DESC LIMIT 1',(seq,idx)).fetchone() or (0,0)
            if old[0]!=version:raise ValueError('Stale step')
            db.execute('INSERT INTO step_log(task,idx,done) VALUES(?,?,?)',(seq,idx,1-old[1]))
            return row['steps'],history(db)[seq]
    finally:db.close()

def panel(seq,steps,log,token,editable,exports=None):
    latest={idx:(v,done) for v,idx,done,_ in log}
    count=sum(done for _,done in latest.values())
    parts=[f'<div class="tasks" id="task-{seq}"><h3>준비 항목 {count} / {len(steps)} 확인</h3>']
    if editable:
        parts.append('<small>모델 제안에는 선택 사항도 있습니다. 공지와 대조한 뒤 항목을 누르세요. 확인은 이 기기에 저장되며 제출과 전체 완료는 별도입니다.</small>')
    for idx,text in enumerate(steps):
        v,done=latest.get(idx,(0,0))
        label=('✓ 확인함' if done else '□ 미확인')+f'　{idx+1}. '+h(text)
        if editable:
            parts.append(f"""<form method=post class=step><input type=hidden name=key value="{h(token)}">
            <input type=hidden name=task value="{seq}"><input type=hidden name=version value="{v}">
            <button name=step value="{idx}" aria-pressed="{'true' if done else 'false'}">{label}</button></form>""")
        else:parts.append('<p>'+label+'</p>')
    if log or exports:
        parts.append('<details><summary>항목별 확인 및 초안 이력</summary>')
        for _,idx,done,at in reversed(log):
            parts.append(f"<p>{idx+1}번 · {'확인' if done else '확인 취소'} · {h(at)} UTC</p>")
        for at in reversed(exports or []):
            parts.append(f"<p>메일 초안 저장 (.eml) · {h(at)} UTC</p>")
        parts.append('</details>')
    parts.append('<p role=status aria-live=polite></p></div>')
    return ''.join(parts)

SCRIPT="""
document.addEventListener('submit',async e=>{
 const f=e.target;
 if(!f.matches('form.step'))return;
 e.preventDefault();
 const button=e.submitter,area=f.closest('.tasks'),idx=button.value;
 const body=new URLSearchParams(new FormData(f));body.set('step',idx);body.set('fragment','1');
 area.querySelectorAll('button').forEach(b=>b.disabled=true);
 try{
  const r=await fetch('/',{method:'POST',body,cache:'no-store'});
  if(!r.ok)throw Error();
  const t=document.createElement('template');t.innerHTML=await r.text();
  const next=t.content.firstElementChild;
  if(!next||next.id!==area.id)throw Error();
  area.replaceWith(next);
  next.querySelectorAll('button')[Number(idx)].focus({preventScroll:true});
  next.querySelector('[role=status]').textContent='이 기기에 저장했습니다.';
 }catch{
  area.querySelector('[role=status]').textContent='최신 상태를 확인할 수 없습니다. 입력 중인 내용을 따로 보관하고 새로고침하세요.';
 }
});
"""
