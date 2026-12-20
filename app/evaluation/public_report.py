import json,html
from pathlib import Path
root=Path(__file__).resolve().parents[1]
h=html.escape
def build():
    parts=[]
    for i in range(2):
        a,b=[json.loads((root/'examples/public'/f'{i}-{j}.json').read_text(encoding='utf8')) for j in range(2)]
        s=a['source']
        assert s==b['source']
        cards=[]
        for r in (a,b):
            d=r['decision']
            label={'silent':'알림 생략','verify':'확인 필요','prepare':'수정 준비'}[d['action']]
            steps=''.join('<li>'+h(v)+'</li>' for v in d['steps'])
            if i==1 and d['action']=='prepare':
                steps+='<li><strong>검토 메모</strong>　공식 기한은 9월 30일까지입니다. 모델이 제안한 더 이른 완료 시점은 의무가 아닙니다.</li>'
            cards.append(f"<article><small>가상 참가자 상황</small><h3>{h(r['profile'])}</h3><b>{label}</b><ol>{steps}</ol><details><summary>모델 판단 근거</summary><p>{h(d['reason'])}</p></details></article>")
        parts.append(f"""<section><small>과거 시점 재생 · {s['date']} 기준</small><h2>{h(s['title'])}</h2>
        <p>{h(s['notice'])} <a href="{h(s['url'])}">공식 공지 원문</a></p><div>{''.join(cards)}</div></section>""")
    doc="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>접수 이후 · 공개 공지 대조</title><style>
    *{box-sizing:border-box}body{margin:0;background:#eff4f1;color:#193b42;font:17px/1.6 'Malgun Gothic',sans-serif;word-break:keep-all;overflow-wrap:anywhere}main{max-width:1050px;margin:auto;padding:22px}section{padding:24px;margin:20px 0;background:white;border-radius:18px}div{display:grid;grid-template-columns:1fr 1fr;gap:18px}article{padding:18px;border:1px solid #cbded6;border-radius:13px}b{display:inline-block;color:#075b46;background:#dff5e9;border-radius:8px;padding:5px 12px}summary,a{cursor:pointer;color:#056354}h2,h3{margin:8px 0 12px}ol{padding-left:22px}small{color:#48616c}@media(max-width:680px){div{grid-template-columns:1fr}main,section{padding:14px}}</style><main><h1>같은 공지에 누구에게 할 일이 생겼을까요?</h1><p>종료된 실제 공지 두 건을 요약해 가상 참가자의 상황만 바꿨습니다. 아래는 당시를 가정한 Deep Agents 판단입니다. 현재 진행 중인 접수 안내가 아닙니다.</p>"""+''.join(parts)+'</main></html>'
    follow=json.loads((root/'examples/public/followup.json').read_text(encoding='utf8'))
    extra=f"""<section><small>추가 실험 · 가상 후속 공지와 가상 완료 기록</small>
    <h2>수정본을 이미 냈다면 어떻게 될까요?</h2>
    <div><article><small>사용자가 저장한 현재 상황</small><p>{h(follow['profile'])}</p></article>
    <article><small>다음 공지에서 불러온 뒤의 판단</small><p>{h(follow['source']['notice'])}</p><b>알림 생략</b></article></div>
    <details><summary>모델이 확인한 근거</summary><p>{h(follow['decision']['reason'])}</p></details>
    <p>이 후속 공지는 실험을 위해 작성했습니다. 실제 기관의 추가 공지나 참가자의 제출 경험이 아닙니다.</p></section>"""
    (root/'공개공지_비교.html').write_text(doc.replace('</main>',extra+'</main>'),encoding='utf8')
if __name__=='__main__':build()

