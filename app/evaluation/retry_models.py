import json
from pathlib import Path
from demo import infer,ROOT
out=ROOT/'runs'/'retry-v2'
out.mkdir(exist_ok=True)
for i,(name,kind,form,source,notice,pending,expected) in enumerate(json.loads((ROOT/'retry_cases.json').read_text(encoding='utf8'))):
    path=out/f'{i}.json'
    if path.exists():continue
    log=[]
    action,reason,due=infer(dict(receipt=dict(id=f'R{i}',type=kind,form=form),source=source,notice=notice,pending=pending),log)
    path.write_text(json.dumps(dict(action=action,reason=reason,tools=log),ensure_ascii=False),encoding='utf8')
    print(i,action,flush=True)

