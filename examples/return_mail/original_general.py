"""Personal follow-up lists for notices outside the consent form workflow."""
import json,sqlite3,os
from datetime import date
from public_agent import assess

def finish(folder,seq,updated_profile):
    """Record a user-confirmed result as a new event, retaining the original decision."""
    updated_profile=updated_profile.strip()
    if not 0<len(updated_profile)<=900:raise ValueError('Enter the current state')
    db=sqlite3.connect(folder/'review.db')
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            found=db.execute('SELECT receipt,record FROM events WHERE seq=?',(seq,)).fetchone()
            if not found:raise ValueError('Unknown event')
            key,raw=found
            prior=json.loads(raw)
            if not prior.get('general') or prior['status']!='plan':raise ValueError('Not an open task')
            for newer, in db.execute('SELECT record FROM events WHERE receipt=? AND seq>?',(key,seq)):
                row=json.loads(newer)
                if row.get('general') and row.get('closes_hold'):raise ValueError('Superseded task')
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
            if r.get('general') and r.get('closes_hold'):return seq,r['event']
        return None,None
    try:
        seq,old=last()
        result=None;replace=False;steps=[]
        if event['source']!='공식':
            status,reason='hold','주최 측 공지인지 먼저 확인하세요.'
        elif old and event['revision']<old['revision']:
            status,reason='silent','이전 차수입니다.'
        elif old and event['revision']==old['revision'] and event['notice']!=old['notice']:
            status,reason='hold','같은 차수의 원문이 다릅니다. 최신 공지를 확인하세요.'
        elif event==old:
            status,reason='silent','같은 공지와 개인 상황을 이미 검토했습니다.'
        else:
            source=dict(title=rid,date=event['date'],notice=event['notice'])
            result=judge(source,event['profile'])
            decision=result['decision']
            status={'silent':'silent','verify':'hold','prepare':'plan'}[decision['action']]
            reason=decision['reason'];steps=decision['steps']
            replace=True
        d=dict(source=event['source'],notice=event['notice'],receipt=dict(id=rid,type='일반 공지',form='개인 상황 대조'))
        row=dict(general=True,event=event,name=f"{rid} · 공지 {event['revision']}차",input=d,status=status,reason=reason,steps=steps,closes_hold=replace,sent=False,trace=result)
        with db:
            db.execute('BEGIN IMMEDIATE')
            if last()[0]!=seq:raise RuntimeError('State changed')
            db.execute('INSERT INTO events(receipt,rev,official,record) VALUES(?,?,0,?)',(key,event['revision'],json.dumps(row,ensure_ascii=False)))
        return row
    finally:db.close()

