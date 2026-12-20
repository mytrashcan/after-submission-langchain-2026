"""Compare explicitly selected versions without transmitting files."""
import argparse,html,json,webbrowser
from pathlib import Path
from packcheck import measure,ROOT
h=html.escape
def compare(folders):
    result=[];prev={}
    for folder in folders:
        current=measure(folder);changes={}
        for ext,row in current.items():
            old=prev.get(ext)
            if not old:change='첫 점검'
            elif not row.get('sha256') or not old.get('sha256'):change='직접 비교 필요'
            elif row['sha256']==old['sha256']:change='동일 파일'
            elif not old['ok'] and not row['ok']:change='변경 · 확인 필요 유지'
            elif old['ok'] and not row['ok']:change='변경 · 새 확인 사항'
            elif not old['ok'] and row['ok']:change='변경 · 형식 확인'
            else:change='변경 · 형식 유지'
            changes[ext]=dict(row,change=change)
        result.append(changes);prev=current
    return result
def write(folders,target):
    result=compare(folders)
    target.mkdir(parents=True,exist_ok=True)
    (target/'versions.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    boxes=[]
    for i,version in enumerate(result,1):
        items=''
        for ext,row in version.items():
            items+=f"""<article><b>{ext.upper()}</b><div><strong class="{'good' if row['ok'] else 'warn'}">{h(row['change'])}</strong><p>{h(row['detail'])}</p><small>{h(row.get('file',''))}</small><details><summary>파일 식별값</summary>{row.get('sha256','없음')}</details></div></article>"""
        boxes.append(f'<section><h2>제출 준비본 {i}</h2>{items}</section>')
    last=result[-1]
    todo=''.join(f"<li>{h(v['detail'])}</li>" for v in last.values() if not v['ok']) or '<li>자동 검사에서 발견한 추가 항목이 없습니다. 제출 화면에서 최종 확인하세요.</li>'
    doc="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>접수 이후 · 제출본 비교</title><style>
    body{background:#f2f5f3;color:#163b42;font:17px/1.65 'Malgun Gothic',sans-serif;word-break:keep-all;overflow-wrap:anywhere}main{max-width:830px;margin:auto;padding:16px}header,section{padding:22px;border-radius:16px;background:white;margin:16px 0}header{background:#143a42;color:white}h1,h2,p{margin:6px 0}article{display:grid;grid-template-columns:52px 1fr;gap:12px;border-top:1px solid #d9e2df;padding:15px 0}small,details{color:#4a626a}summary{cursor:pointer}.good{color:#076654}.warn{color:#9b450a}</style><main><header>접수 이후　 /　 제출본 비교<h1>최신 파일에서 확인할 일</h1><ul>"""+todo+'</ul></header><p>선택한 폴더를 오래된 순서로 검사하고 최신 결과부터 표시합니다. 내용 변경은 파일 식별값으로 구분합니다. 이 프로젝트에 맞춘 형식 검사이며 실제 접수 여부는 확인하지 않습니다.</p>'+''.join(reversed(boxes))+'</main></html>'
    path=target/'compare.html';path.write_text(doc,encoding='utf8');return path
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folders',type=Path,nargs='+')
    p.add_argument('--no-open',action='store_true')
    p.add_argument('--out',type=Path,default=ROOT/'runs/comparison')
    a=p.parse_args()
    result=write(a.folders,a.out)
    print(result)
    if not a.no_open:webbrowser.open(result.resolve().as_uri())

