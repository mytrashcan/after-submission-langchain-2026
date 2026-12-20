import json,sys,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
folder=Path(sys.argv[1])
raw=(root/'holdout.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()==json.loads((folder/'manifest.json').read_text())['dataset']
cases=json.loads(raw)
rows=[];tokens=0
for i,c in enumerate(cases,1):
    d=c['input']
    r=json.loads((folder/f'{i:02}.json').read_text(encoding='utf8'))
    pred=r['action'];gate=pred if d['source']=='공식' else 'hold'
    rows.append((i,c['expected'],pred,gate,r['due']))
    for t in r['tools']:
        for m in t.get('messages',[]): tokens+=(m.get('usage_metadata') or {}).get('total_tokens',0)
lines=['# 접수 이후 | 신규 공지 20건 평가','',
'2026년 12월 9일 · Command Code · DeepSeek V4 Flash · Deep Agents','',
'개발용 8건과 별도로 작성한 가상 공지다. 실행 전에 기대 행동을 정했고 모델에는 공지, 출처, 접수 정보와 대기 상태만 전달했다. 제작자가 만든 시험이며 외부 평가자의 검증은 받지 않았다.','',
'|평가 방식|행동 일치|불필요한 초안|필수 초안 누락|철회 누락|',
'|---|---:|---:|---:|---:|']
for j,label in [(2,'모델 단독'),(3,'출처 조건 적용 시')]:
    count=lambda f:sum(f(r[1],r[j]) for r in rows)
    lines.append(f"|{label}|{count(lambda a,b:a==b)}/{len(rows)}|{count(lambda a,b:a!='draft' and b=='draft')}/{count(lambda a,b:a!='draft')}|{count(lambda a,b:a=='draft' and b!='draft')}/{count(lambda a,b:a=='draft')}|{count(lambda a,b:a=='cancel' and b!='cancel')}/{count(lambda a,b:a=='cancel')}|")
lines+=['','출처 조건은 공식으로 표시되지 않은 입력을 보류하는 규칙이다. 두 번째 행은 저장된 모델 답에 이 조건만 적용한 사후 계산이다. 전체 앱을 20회 재실행한 수치로 해석하지 않는다. 발신자 진위 판별, 문안 품질, 실제 절약 시간은 측정하지 않았다.',
'',f'응답에 기록된 토큰 합계 {tokens:,}. 비용은 제공자 내역에서 확인한다.','',
'|사례|기대|모델|출처 조건 적용|추출 기한|','|---|---|---|---|---|']
for i,a,b,c,d in rows: lines.append(f'|{i}|{a}|{b}|{c}|{d}|')
lines+=['','## 모델 오판 원문']
for i,a,b,c,d in rows:
    if a!=b: lines+=['',f"{i}번 · 기대 {a}, 모델 {b} · {cases[i-1]['input']['source']}",'',cases[i-1]['input']['notice']]
(folder/'score.md').write_text('\n'.join(lines),encoding='utf8')
print(lines[6:10])

