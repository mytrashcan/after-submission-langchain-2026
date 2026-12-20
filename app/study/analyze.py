"""One independent first attempt per person. No identifiers required."""
import json,math,re,statistics as st,sys
from pathlib import Path
root=Path(__file__).resolve().parent
cases=json.loads((root.parent/'retry_cases.json').read_text(encoding='utf8'))
def read(path):
    d=json.loads(path.read_text(encoding='utf-8-sig'))
    if d['version']!=3 or d['arm'] not in ('A','B') or not re.fullmatch('[0-9a-f]{24}',d['run']):raise ValueError(path.name)
    rows=d['results']
    if len(rows)!=8:raise ValueError(path.name)
    for i,r in enumerate(rows):
        if r['case']!=i+1 or r['assisted'] is not (i%2==(d['arm']=='B')):raise ValueError(path.name)
        if r['choice'] not in ('hold','silent','draft','cancel') or type(r['away'])!=bool:raise ValueError(path.name)
        if type(r['seconds']) not in (int,float) or not math.isfinite(r['seconds']) or r['seconds']<=0:raise ValueError(path.name)
        r['correct']=r['choice']==cases[i][6]
    return d
def summarize(folder):
    people={}
    for path in sorted(folder.glob('study3-*.json')):
        d=read(path)
        if d['run'] in people and people[d['run']]!=d:raise ValueError('Conflicting duplicate')
        people[d['run']]=d
    if not people:return '신규 참여 결과가 없습니다.'
    counts=[sum(p['arm']==a for p in people.values()) for a in 'AB']
    lines=[f'첫 참여 기록 {len(people)}건 · A {counts[0]} / B {counts[1]}', '동일 실행번호 중복은 한 번만 집계했다. 같은 사람이 여러 번 참여했는지는 진행자가 확인해야 한다.']
    if counts[0]!=counts[1]:lines.append('두 조건의 문항 배정이 완전히 균형을 이루지 않았다.')
    for exclude in [False,True]:
        group=[p for p in people.values() if not exclude or not any(r['away'] for r in p['results'])]
        if not group:continue
        lines.append(('화면 이탈이 없었던 기록만' if exclude else '전체 기록')+f' · {len(group)}건')
        paired=[]
        for mode in [False,True]:
            sets=[[r for r in p['results'] if r['assisted']==mode] for p in group]
            correct=[sum(r['correct'] for r in rows) for rows in sets]
            times=[st.median(r['seconds'] for r in rows) for rows in sets]
            paired.append((correct,times))
            lines.append(('AI 제안' if mode else '직접 판단')+f" · 정답 {sum(correct)}/{4*len(group)} · 개인별 중앙시간의 중앙값 {st.median(times):.2f}초")
        for j,label in enumerate(['정답 수','시간(초)']):
            diffs=[b-a for a,b in zip(paired[0][j],paired[1][j])]
            lines.append(f'{label} 개인별 차이 중앙값(AI 제안에서 직접 판단을 뺀 값) {st.median(diffs):+.2f}')
    return '\n'.join(lines+['사전 생성된 제안을 읽고 선택하는 단계만 측정했다. 전체 업무 시간이나 인과 효과로 일반화하지 않는다.'])
if __name__=='__main__':print(summarize(Path(sys.argv[1]) if len(sys.argv)>1 else root/'results'))

