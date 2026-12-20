"""Build the offline evidence reader from shipped records."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def build():
    items=[]
    for i in range(1,7):
        path=ROOT/'examples'/f'story-{i}.json'
        record=json.loads(path.read_text(encoding='utf8'))
        calls=[t for t in record['tools'] if 'tool' in t]
        if calls:
            assert calls[0]['result']==record['input']
            assert calls[-1]['args'][0]==record['proposal']
        items.append(dict(input=record['input'],calls=calls,proposal=record['proposal'],status=record['status'],reason=record['reason'],draft=record['review_copy'],model=record['model'],path=path.relative_to(ROOT).as_posix(),sha=hashlib.sha256(path.read_bytes()).hexdigest()))
    for rel in ['fresh/05','deadline/0-1']:
        path=ROOT/'examples'/(rel+'.json')
        r=json.loads(path.read_text(encoding='utf8'))
        items.append(dict(input=r['input'],calls=[t for t in r['tools'] if 'tool' in t],proposal=r['proposal'],status=r['status'],reason=r['reason'],draft=r['review_copy'],model=r['model'],path=path.relative_to(ROOT).as_posix(),sha=hashlib.sha256(path.read_bytes()).hexdigest()))
    for rel in ['triage/01_donghwa_bounce','triage/02_aifactory_9326','triage/03_unrelated_photo_contest','extension/notice272']:
        path=ROOT/'examples'/(rel+'.json')
        r=json.loads(path.read_text(encoding='utf8'))
        dec=r['decision']; n=r['notice']
        rid=dec['matched_id'] if dec['matched_id']!='none' else '미매칭'
        inp=dict(source=f"파일 입력 ({n['filename']})",revision=2 if rel=='extension/notice272' else 1,notice=(n.get('subject','')+'\n' if n.get('subject') else '')+n['body'],
                 receipt=dict(id=rid,type='자동 파일 분류',form=n['format'].upper()))
        logged_tools={c.get('tool') for c in r.get('tools',[]) if 'tool' in c}
        extra_tools=[tc.get('name') for m in r.get('messages',[]) for tc in (m.get('tool_calls') or []) if tc.get('name') and tc.get('name') not in logged_tools]
        items.append(dict(input=inp,calls=[t for t in r['tools'] if 'tool' in t],extra_tools=extra_tools,proposal=dec['action'],status=dec['action'],
                          reason=dec['reason'],draft='',steps=dec.get('steps',[]),deadline=dec.get('deadline',''),triage=True,
                          model=r['model'],path=path.relative_to(ROOT).as_posix(),sha=hashlib.sha256(path.read_bytes()).hexdigest()))
    return (ROOT/'start_template.html').read_text(encoding='utf8').replace('/*RECORDS*/[]',json.dumps(items,ensure_ascii=False).replace('<',r'\u003c'))
if __name__=='__main__':(ROOT/'START.html').write_text(build(),encoding='utf8')

