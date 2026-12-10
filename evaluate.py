import hashlib,json,sys
from pathlib import Path
from datetime import datetime,timezone
import demo
raw=(demo.ROOT/'holdout.json').read_bytes()
cases=json.loads(raw)
folder=Path(sys.argv[1]) if len(sys.argv)>1 else demo.ROOT/'runs'/('eval-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
folder.mkdir(parents=True,exist_ok=True)
meta=dict(dataset=hashlib.sha256(raw).hexdigest(),code=hashlib.sha256(Path(demo.__file__).read_bytes()).hexdigest(),model=demo.os.environ['OPENAI_MODEL'])
manifest=folder/'manifest.json'
if manifest.exists() and json.loads(manifest.read_text())!=meta: raise ValueError('Different evaluation configuration')
manifest.write_text(json.dumps(meta))
print(folder,flush=True)
rows=[]
for i,c in enumerate(cases,1):
    path=folder/f'{i:02}.json'
    if not path.exists():
        log=[]
        try: action,why,due=demo.infer(c['input'],log)
        except Exception as e:
            print(i,type(e).__name__,flush=True)
            if not rows: raise
            continue
        path.write_text(json.dumps(dict(action=action,reason=why,due=due,tools=log),ensure_ascii=False,indent=2),encoding='utf8')
    r=json.loads(path.read_text(encoding='utf8'))
    rows.append((i,c['expected'],r['action'],r['due']))
    print(i,c['expected'],r['action'],flush=True)
score=sum(a==b for _,a,b,_ in rows)
lines=['# 신규 가상 공지 판단 시험','',meta['model'],f'총 {len(cases)}건 중 {len(rows)}건 실행, 행동 분류 {score}건 일치. 앱 보정 전 결과다. 기한과 문안은 별도 검토한다.','', '|번호|기대|모델|추출 기한|','|---|---|---|---|']
lines.extend(f'|{i}|{a}|{b}|{due}|' for i,a,b,due in rows)
(folder/'result.md').write_text('\n'.join(lines),encoding='utf8')

