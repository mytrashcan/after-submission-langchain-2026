"""Personal follow-up lists for notices outside the consent form workflow."""
import json,sqlite3,secrets
from datetime import date
from progress_steps import active_plan,pending

def assess(source,profile):
    from public_agent import assess as live
    return live(source,profile)

def finish(folder,seq,updated_profile):
    """Record a user-confirmed result as a new event, retaining the original decision."""
    updated_profile=updated_profile.strip()
    if not 0<len(updated_profile)<=900:raise ValueError('Enter the current state')
    db=sqlite3.connect(folder/'review.db')
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            key,prior=active_plan(db,seq)
            event=dict(prior['event'],profile=updated_profile)
            row=dict(general=True,event=event,name=prior['name'],input=prior['input'],status='done',
                     reason='사용자가 완료를 기록했습니다. '+updated_profile,steps=[],closes_hold=True,
                     completed_seq=seq,sent=False,trace=None,
                     finished_at=db.execute('SELECT CURRENT_TIMESTAMP').fetchone()[0])
            db.execute('INSERT INTO events(receipt,rev,official,record) VALUES(?,?,0,?)',
                       (key,event['revision'],json.dumps(row,ensure_ascii=False)))
    finally:db.close()

def plan(folder,event,judge=assess):
    if set(event)!={'mode','id','notice','source','profile','revision','date'} or event['mode']!='general':raise ValueError('schema')
    if not all(isinstance(event[k],str) and event[k].strip() for k in ['id','notice','source','profile']):raise ValueError('missing evidence')
    date.fromisoformat(event['date'])
    if type(event['revision'])!=int or event['revision']<1:raise ValueError('revision')
    rid=event['id'];key='general/'+rid
    db=sqlite3.connect(folder/'review.db')
    def last():
        for seq,record in db.execute('SELECT seq,record FROM events WHERE receipt=? ORDER BY seq DESC',(key,)):
            r=json.loads(record)
            if r.get('general') and r.get('closes_hold'):return seq,r
        return None,None
    try:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS pending_plan(receipt TEXT PRIMARY KEY,token TEXT,rev INTEGER,notice TEXT)')
        guard=pending(db).get(key)
        seq,prior=last()
        old=prior['event'] if prior else None
        conflict=False
        result=None;replace=False;steps=[]
        if event['source']!='공식':
            status,reason='hold','주최 측 공지인지 먼저 확인하세요.'
        elif guard and event['revision']<guard[1]:
            status,reason='silent','더 최신 공지를 확인 중입니다.'
        elif guard and event['revision']==guard[1] and event['notice']!=guard[2]:
            conflict=replace=True
            status,reason='hold','검토 중인 같은 차수의 원문과 다릅니다. 공식 원문을 확인해 더 높은 차수로 입력하세요.'
        elif old and event['revision']<old['revision']:
            status,reason='silent','이전 차수입니다.'
        elif old and event['revision']==old['revision'] and (prior.get('conflict') or event['notice']!=old['notice']):
            conflict=replace=True
            status,reason='hold','같은 차수의 원문이 다릅니다. 이전 목록을 닫았습니다. 공식 원문을 확인하고 더 높은 차수로 입력하세요.'
        elif not guard and event==old:
            status,reason='silent','같은 공지와 개인 상황을 이미 검토했습니다.'
        else:
            source=dict(title=rid,date=event['date'],notice=event['notice'])
            # Persist the reservation before the network call, including on interruption.
            guard=(secrets.token_hex(16),event['revision'],event['notice'])
            db.execute('INSERT OR REPLACE INTO pending_plan VALUES(?,?,?,?)',(key,*guard))
            db.commit()
            result=judge(source,event['profile'])
            decision=result['decision']
            status={'silent':'silent','verify':'hold','prepare':'plan'}[decision['action']]
            reason=decision['reason'];steps=decision['steps']
            replace=True
        d=dict(source=event['source'],notice=event['notice'],receipt=dict(id=rid,type='일반 공지',form='개인 상황 대조'))
        row=dict(general=True,event=event,name=f"{rid} · 공지 {event['revision']}차",input=d,status=status,reason=reason,steps=steps,closes_hold=replace,sent=False,trace=result)
        if conflict:row['conflict']=True
        with db:
            if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
            if last()[0]!=seq or pending(db).get(key)!=guard:raise RuntimeError('State changed')
            if replace:db.execute('DELETE FROM pending_plan WHERE receipt=?',(key,))
            db.execute('INSERT INTO events(receipt,rev,official,record) VALUES(?,?,0,?)',(key,event['revision'],json.dumps(row,ensure_ascii=False)))
        return row
    finally:db.close()

