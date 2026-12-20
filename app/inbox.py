"""Process one locally supplied, redacted notice. One revision stream per receipt."""
import json,os,sys
import re,secrets
from pathlib import Path
from demo import ROOT,infer
from review import Ledger

def deadlines(text):
    pattern=r'\d{1,2}\s*월\s*\d{1,2}\s*일(?:\s*(?:오전|오후)?\s*(?:\d{1,2}\s*시(?:\s*\d{1,2}\s*분)?|\d{1,2}:\d{2}|정오|자정))?'
    return {re.sub(r'\s+','',x) for x in re.findall(pattern,text)}

def process(folder,event,judge=infer):
    r=event['receipt']; rid=r['id']; v=event['revision']
    if type(v)!=int or v<1 or not all(isinstance(x,str) and x.strip() for x in
        [rid,r['form'],r['type'],event['notice'],event['source']]): raise ValueError('Invalid event')
    folder.mkdir(parents=True,exist_ok=True)
    ledger=Ledger(folder/'review.db')
    db=ledger.db
    db.execute('CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,receipt TEXT,rev INTEGER,official INTEGER,record TEXT)')
    def snapshot():
        last=db.execute('SELECT rev,record FROM events WHERE receipt=? AND official=1 ORDER BY rev DESC,seq DESC LIMIT 1',(rid,)).fetchone()
        active=db.execute("SELECT id,state FROM drafts WHERE receipt=? AND state IN ('pending','approved')",(rid,)).fetchone()
        recent=db.execute("SELECT id,state FROM drafts WHERE receipt=? ORDER BY id DESC LIMIT 1",(rid,)).fetchone()
        rejected=recent[0] if recent and recent[1]=='rejected' else None
        return last,active,rejected
    def guard():
        return db.execute('SELECT revision,token,notice FROM checking WHERE receipt=?',(rid,)).fetchone()
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            last,active,rejected=before=snapshot()
            prior_guard=guard()
        token=None
        old=json.loads(last[1])['input'] if last else None
        pending=declined=None
        if active or rejected:
            for record, in db.execute('SELECT record FROM events WHERE receipt=? ORDER BY seq DESC',(rid,)):
                row=json.loads(record)
                if rejected and row.get('relation')=='ended':break
                if rejected and row.get('review_id')==rejected:
                    declined=row['input']['notice'];break
                if active and row.get('review_id')==active[0]:
                    pending=row['input']['notice'];break
        d=dict(event,pending=pending)
        if declined:d['rejected_notice']=declined
        if last and json.loads(last[1])['status']=='hold' and v>last[0]:
            d['previous_unresolved_notice']=old['notice']
        official=event['source']=='공식'
        log=[];due='';proposal=None;accept=False;relation=None
        if not official: action,why='hold','출처를 먼저 확인하세요.'
        elif prior_guard and v<prior_guard[0]:action,why='silent','더 최신 공지가 검토 중입니다.'
        elif prior_guard and v==prior_guard[0] and d['notice']!=prior_guard[2]:
            action,why='hold','검토 중인 공지와 같은 차수의 원문이 다릅니다. 다음 차수로 확인하세요.'
        elif last and v<last[0]: action,why='silent','이미 확인한 공지보다 이전 버전입니다.'
        elif last and v==last[0] and d['notice']!=old['notice']: action,why='hold','같은 버전의 원문이 서로 다릅니다.'
        elif r['type']=='팀' and re.search(r'팀\s*대표(?:자)?만',d['notice']) and r.get('role') not in ('대표','팀원'):
            action,why='hold','팀 대표에게만 적용됩니다. 접수 정보에 대표 여부를 추가하세요.'
            accept=True
        elif old and d['notice']==old['notice'] and r==old['receipt']:
            action,why='silent','이미 검토한 공지와 접수 정보가 같습니다.'
            accept=json.loads(last[1])['status']!='hold'
        else:
            # Commit before the network call. A failed or interrupted review stays locked
            # until this notice is retried or a newer official decision supersedes it.
            if active or prior_guard:
                token=secrets.token_hex(16)
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    if snapshot()!=before or guard()!=prior_guard:raise RuntimeError('Retry changed notice')
                    db.execute('INSERT OR REPLACE INTO checking VALUES(?,?,?,?)',(rid,v,token,d['notice']))
            proposal,why,due=judge(d,log)
            action=proposal
            relation=next((t.get('relation') for t in log if t.get('tool')=='decide'),None)
            if action not in ('draft','hold','silent','cancel'): raise ValueError('Unexpected action')
            if active or declined:
                if relation=='ended':
                    action='cancel' if active else 'silent'
                elif relation=='unchanged' and action in ('draft','silent'):
                    action='silent'
                    why=('거절한 요청과 같은 내용입니다. ' if declined else '기존 요청과 같은 내용입니다. ')+why
                elif relation=='unclear' or (relation=='changed' and action=='silent'):
                    action,why='hold','기존 요청에 미치는 영향을 확인하세요. '+why
                elif active and action=='silent' and relation not in ('unrelated','unchanged') and r['form']!='v2':
                    action,why='hold','기존 승인을 유지할 근거가 부족합니다. '+why
                elif declined and action=='draft' and relation not in ('changed','unrelated'):
                    action,why='hold','거절한 요청과 달라진 점을 먼저 확인하세요. '+why
            if action=='draft' and (not due.strip() or due not in d['notice'] or 'v2' not in d['notice'] or not any(k in d['notice'] for k in ('메일','전자우편','이메일','email'))):
                action,why='hold','기한, v2 양식 또는 이메일 제출 근거를 확인하세요.'
            if action=='draft' and pending==d['notice']: action,why='silent','이미 검토 중입니다.'
            if (pending or declined) and action in ('silent','draft') and relation not in ('unrelated','ended'):
                added=deadlines(d['notice'])-deadlines(pending or declined)
                changed=bool(re.search(r'(기한|마감).{0,40}(정정|변경|연장|단축|앞당)',d['notice']))
                if (added or changed) and not (action=='draft' and len(added)==1 and deadlines(due)==added):
                    action,why='hold','기한 변경 가능성이 있습니다. 정정 공지에서 새 마감일을 확인하세요.'
            if action=='cancel': action='cancelled' if active else 'silent'
            if active and r['form']=='v2' and action=='silent':
                action,why='cancelled','접수 양식이 v2로 갱신되어 이전 초안을 닫았습니다.'
            accept=True
        if prior_guard and official and v>prior_guard[0] and accept:
            d['interrupted_notice']=prior_guard[2]
            if action=='silent' and relation!='ended':
                action,why='hold','중단된 공지의 영향을 확인하지 못했습니다. 이전 승인을 해제합니다. 최신 제출 조건을 확인해 새 차수로 입력하세요.'
        row=dict(name=f'{rid} · 공지 {v}차',input=d,status=action,reason=why,proposal=proposal,relation=relation,
                 tools=log,review_copy='',sent=False,model=os.getenv('OPENAI_MODEL') if proposal else None)
        row['closes_hold']=bool(accept and action!='hold' and (not old or v>last[0] or r!=old['receipt']))
        with db:
            db.execute('BEGIN IMMEDIATE')
            if snapshot()!=before: raise RuntimeError('State changed during review. Retry.')
            current=guard()
            if token:
                if not current or current[1]!=token:raise RuntimeError('Superseded review')
                db.execute('DELETE FROM checking WHERE receipt=?',(rid,))
            elif current!=prior_guard:raise RuntimeError('Review changed. Retry.')
            elif current and official and v>current[0] and accept:
                db.execute('DELETE FROM checking WHERE receipt=?',(rid,))
            if action=='cancelled' or (active and official and action=='hold'):
                ledger._cancel(rid)
                if action=='hold':
                    row['reason']+=' 새 공식 정보가 불확실해 이전 초안의 승인을 해제했습니다.'
            if action=='draft':
                ledger._cancel(rid)
                body=f'기한 {due} · 서명, 첨부 파일과 수신처 확인 필요\n\n[동의서 보완] {rid}\n안녕하세요. 접수번호 {rid}의 동의서 v2를 보완 제출합니다. 기존 접수 건에 반영 부탁드립니다.'
                i=db.execute("INSERT INTO drafts(receipt,body,state) VALUES(?,?,'pending')",(rid,body)).lastrowid
                db.execute("INSERT INTO history(draft,action) VALUES(?,'pending')",(i,))
                row.update(review_id=i,review_copy=body)
            db.execute('INSERT INTO events(receipt,rev,official,record) VALUES(?,?,?,?)',(rid,v,int(accept),json.dumps(row,ensure_ascii=False)))
        return row
    finally: ledger.close()

if __name__=='__main__':
    event=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
    print(process(ROOT/'runs/inbox',event)['status'])

