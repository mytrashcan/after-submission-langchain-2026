"""Process one locally supplied, redacted notice. One revision stream per receipt."""
import json,os,sys
import re
from pathlib import Path
from demo import ROOT,infer
from review import Ledger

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
        return last,active
    try:
        last,active=before=snapshot()
        old=json.loads(last[1])['input'] if last else None
        pending=None
        if active:
            for record, in db.execute('SELECT record FROM events WHERE receipt=? ORDER BY seq DESC',(rid,)):
                row=json.loads(record)
                if row.get('review_id')==active[0]:
                    pending=row['input']['notice'];break
        d=dict(event,pending=pending)
        if last and json.loads(last[1])['status']=='hold' and v>last[0]:
            d['previous_unresolved_notice']=old['notice']
        official=event['source']=='공식'
        log=[];due='';proposal=None;accept=False
        if not official: action,why='hold','출처를 먼저 확인하세요.'
        elif last and v<last[0]: action,why='silent','이미 확인한 공지보다 이전 버전입니다.'
        elif last and v==last[0] and d['notice']!=old['notice']: action,why='hold','같은 버전의 원문이 서로 다릅니다.'
        elif r['type']=='팀' and re.search(r'팀\s*대표(?:자)?만',d['notice']) and r.get('role') not in ('대표','팀원'):
            action,why='hold','팀 대표에게만 적용됩니다. 접수 정보에 대표 여부를 추가하세요.'
        elif old and d['notice']==old['notice'] and r==old['receipt']:
            action,why='silent','이미 검토한 공지와 접수 정보가 같습니다.'
            accept=json.loads(last[1])['status']!='hold'
        else:
            proposal,why,due=judge(d,log)
            action=proposal
            if action not in ('draft','hold','silent','cancel'): raise ValueError('Unexpected action')
            if action=='draft' and (not due.strip() or due not in d['notice'] or 'v2' not in d['notice'] or not any(k in d['notice'] for k in ('메일','전자우편','이메일','email'))):
                action,why='hold','기한, v2 양식 또는 이메일 제출 근거를 확인하세요.'
            if action=='draft' and pending==d['notice']: action,why='silent','이미 검토 중입니다.'
            if action=='cancel': action='cancelled' if active else 'silent'
            if active and r['form']=='v2' and action=='silent':
                action,why='cancelled','접수 양식이 v2로 갱신되어 이전 초안을 닫았습니다.'
            accept=True
        row=dict(name=f'{rid} · 공지 {v}차',input=d,status=action,reason=why,proposal=proposal,
                 tools=log,review_copy='',sent=False,model=os.getenv('OPENAI_MODEL') if proposal else None)
        row['closes_hold']=bool(accept and action!='hold' and (not old or v>last[0] or r!=old['receipt']))
        with db:
            db.execute('BEGIN IMMEDIATE')
            if snapshot()!=before: raise RuntimeError('State changed during review. Retry.')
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

