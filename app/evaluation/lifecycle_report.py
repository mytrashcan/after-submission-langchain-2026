from pathlib import Path
from html import escape as h
import json,sys
root=Path(__file__).resolve().parents[1]
base=root/'examples/lifecycle'
def read(p):return json.loads(p.read_text(encoding='utf8'))
cases=read(root/'lifecycle_cases.json')
rows=read(base/'results.json')
names={'silent':'추가 조치 없음','draft':'초안 작성','cancel':'취소 제안','cancelled':'취소','hold':'확인 보류','rejected':'거절','approved':'승인','approve':'승인','reject':'거절',None:'호출 없음'}
titles=['첫 요청을 거절했다','표현만 바뀐 요청은 다시 띄우지 않았다','기한이 바뀌어 새 초안을 승인했다','장소 변경에는 승인을 유지했다','팀이 면제되어 승인을 취소했다','전달받은 소식은 보류했다','대표 여부를 몰라 보류했다','뒤늦게 도착한 이전 차수는 건너뛰었다']
assert len(rows)==len(cases)==len(titles)
doc="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>접수 이후 · 거절과 승인 이력</title>
<style>body{font:17px/1.65 'Malgun Gothic',sans-serif;background:#f1f6f5;color:#15363d;max-width:780px;margin:3em auto;padding:0 16px;word-break:keep-all;overflow-wrap:anywhere}article{background:white;padding:1.3em;margin:1em 0;border-radius:14px}a,summary,b{color:#006457}summary{cursor:pointer}h1,h2{line-height:1.4}h2{font-size:1.22em;margin:.4em 0}small{color:#48606a}p{margin:.7em 0}details{border-top:1px solid #dae5e4;padding-top:.7em}</style>
<a href="START.html">← 접수 이후</a><h1>한 번 거절한 요청이 다시 오면?</h1>
<p>가상 팀 접수 LAB-72의 공지를 도착 순서로 읽어 보세요. 3번째에 승인한 초안이 4번째에는 유지되고 5번째에는 취소됩니다. 각 단계에서 판단 근거를 펼칠 수 있습니다.</p>"""
doc+=f"<b>행동과 초안 상태 일치 {sum(r['passed'] for r in rows)} / {len(rows)}단계</b> · 모델 판단 5건 · 앱 규칙만 적용 3건<p>거절과 승인은 시험 전에 정한 선택입니다. 한 흐름을 검증했으며 메일은 발송하지 않았습니다.</p>"
for i,(c,r,title) in enumerate(zip(cases,rows,titles),1):
 e=c['event'];raw=read(base/f'{i}.json')
 assert r['event']==i and raw['status']==r['actual'] and raw['proposal']==r['proposal']
 state=' · '.join(f'초안 {j} {names[s]}' for j,s in enumerate(r['states'],1))
 choice=' → 사용자 '+names[c['choice']] if c['choice'] else ''
 doc+=f"""<article><small>{i:02}　{h(e['source'])} · {e['revision']}차　{'일치' if r['passed'] else '불일치'}</small><h2>{title}</h2><p>{h(e['notice'])}</p>
 <p>모델 {names[r['proposal']]} → 앱 {names[r['actual']]}{choice}</p><p><b>{state}</b></p>
 <details><summary>판단 근거와 기대값</summary><p>{h(raw['reason'])}</p>기대 행동은 {names[c['expected']]}, 마지막 초안의 기대 상태는 {names[c['state']]}입니다. <a href="examples/lifecycle/{i}.json">실행 기록</a></details></article>"""
doc+='<a href="lifecycle_cases.json">입력과 기대값</a> · <a href="examples/lifecycle/results.json">전체 결과</a> · <a href="START.html">처음으로</a></html>'
p=root/'lifecycle.html'
if '--build' in sys.argv:p.write_text(doc,encoding='utf8')
elif p.read_text(encoding='utf8')!=doc:raise ValueError('Rebuild lifecycle.html')
