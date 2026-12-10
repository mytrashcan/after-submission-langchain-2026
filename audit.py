"""Score the model decision separately from the final application state."""
import json,sys
from pathlib import Path
p=Path(sys.argv[1])
data=json.loads(p.read_text(encoding='utf8'))
if data['mode']!='Deep Agents': raise SystemExit('Live trace required')
lines=['# 실모델 실행 검증','',f"모델 {data['model']} · 가상 개발 사례 · 외부 메일 발송 없음",'',
       '|사례|모델 기대|모델 판단|최종 상태|원문 조회 후 판단|','|---|---|---|---|---|']
raw=final=traced=tokens=0
for r in data['rows']:
    expected={'rejected':'draft','cancelled':'cancel'}.get(r['expected'],r['expected'])
    calls=[t.get('tool') for t in r['tools']]
    ok='read_evidence' in calls and 'decide' in calls and calls.index('read_evidence')<calls.index('decide')
    raw+=expected==r['proposal']
    final+=r['expected']==r['status']
    traced+=ok
    for t in r['tools']:
        for m in t.get('messages',[]):
            tokens+=(m.get('usage_metadata') or {}).get('total_tokens',0)
    lines.append(f"|{r['name']}|{expected}|{r['proposal']}|{r['status']}|{'확인' if ok else '미확인'}|")
n=len(data['rows'])
lines+=['',f'모델 행동 일치 {raw}/{n} · 최종 상태 일치 {final}/{n} · 도구 순서 확인 {traced}/{n}',
        '',f'응답에 기록된 토큰 합계 {tokens:,}. 실제 과금은 제공자 내역에서 확인한다.',
        '', '거절 사례의 모델 기대 행동은 초안 준비다. 이후 사용자의 거절 입력을 앱이 처리한다. 철회 판단은 앱에서 취소 상태로 변환한다. 이 평가는 행동 분류만 비교하며 문구 품질과 미공개 사례 성능은 별도 검증이 필요하다.']
p.with_name('audit.md').write_text('\n'.join(lines),encoding='utf8')
print(raw,final,traced,n,tokens)

