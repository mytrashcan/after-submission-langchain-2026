"""Post-hoc regression replay. No paid calls. Never treat as independent validation."""
import json,tempfile,sys,re
from pathlib import Path
from inbox import process
folder=Path(sys.argv[1])
cases=json.loads((Path(__file__).resolve().parents[1] / 'holdout.json').read_text(encoding='utf8'))
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    for i,c in enumerate(cases,1):
        d=dict(c['input']); pending=d.pop('pending')
        if pending:
            seed=dict(d,source='공식',notice=pending,revision=1)
            due=re.search(r'12월 .+?(?:시|정오)',pending)[0]
            assert process(Path(tmp),seed,lambda *_:('draft','사전 상태 구성',due))['status']=='draft'
        answer=json.loads((folder/f'{i:02}.json').read_text(encoding='utf8'))
        def replay(evidence,log):
            assert all(evidence[k]==v for k,v in c['input'].items())
            return answer['action'],answer['reason'],answer['due']
        row=process(Path(tmp),dict(d,revision=2),replay)
        actual={'cancelled':'cancel'}.get(row['status'],row['status'])
        rows.append(dict(id=i,expected=c['expected'],model=answer['action'],actual=actual,reason=row['reason']))
(folder/'regression.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print(sum(r['actual']==r['expected'] for r in rows),len(rows))

