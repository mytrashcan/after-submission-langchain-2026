"""Offline comparison. Only the saved decisions populate the model panels."""
from pathlib import Path
from html import escape as h
import json,sys
root=Path(__file__).resolve().parents[1]
base=root/'examples/return_mail'
def read(n):return json.loads((base/n).read_text(encoding='utf8'))
data=read('cases.json')
notes=read('review.json')
labels=['정상 접수 확인','용량 초과로 반송','반송 사유 미확인','처음 출품','재접수까지 완료','주소 오류로 반송']
states={'silent':'알림 생략','hold':'먼저 확인','plan':'재접수 준비'}
mapping={'silent':'silent','verify':'hold','prepare':'plan'}
assert len(labels)==len(data['cases'])==len(notes)
tabs=[];panels=[];hits=0
for i,((profile,expected),name,note) in enumerate(zip(data['cases'],labels,notes),1):
 r=read(f'{i}.json')
 assert r['profile']==profile and r['source']['notice']==data['event']['notice']
 d=r['decision'];actual=mapping[d['action']];hits+=actual==expected
 tabs.append(f'<button aria-controls="p{i}" aria-pressed="{str(i==2).lower()}">{i}　{name}</button>')
 steps=''.join('<li>'+h(s)+'</li>' for s in d['steps'])
 if actual=='hold':steps='<li>먼저 반송 사유를 확인하세요. 아래는 조건이 맞는 경우의 제안입니다.<details><summary>모델의 원래 제안 보기</summary><ol>'+steps+'</ol></details></li>'
 panels.append(f'''<article id="p{i}" {'' if i==2 else 'hidden'}>
 <small>가상 참가 이력 {i}</small><p class="profile">{h(profile)}</p>
 <h2>{states[actual]}</h2><p>{h(d['reason'])}</p><ol>{steps}</ol>
 <aside><b>제작자 검토 · 기대 행동은 {states[expected]}</b><p>{h(note)}</p></aside>
 <a href="examples/return_mail/{i}.json">모델 입력과 도구 호출 기록</a></article>''')
doc=f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>반송 사유에 따라 달라지는 재접수 판단 | 접수 이후</title>
<style>
*{{box-sizing:border-box}}body{{margin:auto;max-width:1010px;padding:28px 18px 60px;background:#f3f6f5;color:#163539;font:17px/1.68 'Malgun Gothic',sans-serif;word-break:keep-all;overflow-wrap:anywhere}}
a{{color:#065f54;text-underline-offset:4px}}header,article{{padding:24px;border-radius:15px;background:white}}header{{margin:18px 0}}h1,h2{{line-height:1.36;margin:10px 0}}h1{{font-size:clamp(24px,4vw,34px)}}h2{{color:#075e50}}small,footer{{color:#455c65}}main{{display:grid;grid-template-columns:240px 1fr;gap:20px}}button{{font:inherit;text-align:left;display:block;width:100%;padding:12px;margin-bottom:7px;border:1px solid #bdceca;border-radius:9px;background:white;color:inherit;cursor:pointer}}button[aria-pressed=true]{{background:#114847;color:white;font-weight:bold}}button:focus-visible{{outline:3px solid #bb5810;outline-offset:2px}}.profile{{font-weight:bold;border-bottom:1px solid #cad8d5;margin-top:4px;padding-bottom:17px}}aside{{background:#e6f2ee;padding:15px;margin:18px 0}}aside p{{margin:5px 0}}li{{margin:8px 0}}footer{{margin-top:18px;font-size:15px}}
@media(max-width:650px){{main{{display:block}}nav{{display:grid;grid-template-columns:1fr 1fr;gap:5px;margin-bottom:12px}}button{{font-size:15px;margin:0;padding:9px 6px}}header,article{{padding:16px}}}}
</style><a href="START.html">← 접수 이후</a>
<header><small>한국장애인개발원 · 2026년 5월 6일 공지 당시를 가정한 재생</small>
<h1>메일이 반송되면 누구나 다시 낼 수 있을까요?</h1>
<p>장애인식개선 동화 공모전에서는 기한 안에 응모했지만 용량 초과로 반송된 경우에만 재접수를 받았습니다. 아래에서 참가 이력을 바꿔 보세요.</p>
<details><summary>모델이 읽은 공지 요약과 출처</summary><p>{h(data['event']['notice'])}</p><a href="{h(data['url'])}">한국장애인개발원 공지 원문</a></details></header>
<main><nav aria-label="참가 이력 선택">{''.join(tabs)}</nav><div aria-live="polite">{''.join(panels)}</div></main>
<footer>사전에 정한 행동과 {hits}/6건 일치 · 같은 공지 한 건에 가상 이력 여섯 가지를 적용했습니다. 이 수치는 행동 분류만 평가합니다. 근거와 준비 목록의 누락은 각 화면의 제작자 검토에 표시했습니다. 실제 메일을 조회하거나 전송하지 않았습니다. <a href="examples/return_mail/cases.json">입력과 평가 기준</a></footer>
<script>for(const b of document.querySelectorAll('button'))b.onclick=()=>{{for(const x of document.querySelectorAll('button')){{x.setAttribute('aria-pressed',x===b);document.getElementById(x.getAttribute('aria-controls')).hidden=x!==b}}}}</script></html>'''
p=root/'return_mail.html'
if '--build' in sys.argv:p.write_text(doc,encoding='utf8')
elif p.read_text(encoding='utf8')!=doc:raise ValueError('Stale report')
