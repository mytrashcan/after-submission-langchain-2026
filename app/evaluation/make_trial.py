import json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
folder=Path(sys.argv[1])
cases=json.loads((root/'holdout.json').read_text(encoding='utf8'))
items=[]
for i in [1,4,2,3,10,11,7,20,15,16,5,6,14,17,8,9]:
    r=json.loads((folder/f'{i:02}.json').read_text(encoding='utf8'))
    items.append(dict(id=i,**cases[i-1],suggestion=r['action'],reason=r['reason']))
source=(root/'trial_template.html').read_text(encoding='utf8')
(root/'시간비교.html').write_text(source.replace('/*DATA*/[]',json.dumps(items,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')

