"""Offline checks specific to AIFactory 9326. Never uploads submission files."""
import argparse,html,json,webbrowser,zipfile,hashlib
from pathlib import Path
from pypdf import PdfReader
from mutagen.mp4 import MP4
ROOT=Path(__file__).resolve().parent
SOURCE='https://aifactory.space/en/competitions/9326'
def measure(path):
    folder=Path(path)
    if not folder.is_dir():raise ValueError('Choose a submission folder')
    result={}
    for ext in ['pdf','mp4','zip']:
        matches=[p for p in folder.iterdir() if p.is_file() and p.suffix.lower()=='.'+ext]
        if len(matches)!=1:
            result[ext]=dict(ok=False,detail=f'후보 {len(matches)}개. 점검할 파일 하나만 선택하세요.');continue
        f=matches[0]
        try:
            if ext=='pdf':
                doc=PdfReader(f)
                cover=doc.pages[0].extract_text() or ''
                temp='임시' in cover or '미정' in cover
                detail=f'{len(doc.pages)}쪽 · '+('표지에 임시 표기가 있습니다. 등록 팀명으로 교체하세요.' if temp else '표지의 실제 등록명 일치는 직접 확인하세요.')
                ok=len(doc.pages)==10 and bool(cover.strip()) and not temp
            elif ext=='mp4':
                duration=MP4(f).info.length
                ok=0<duration<=180
                detail=f'{duration:.2f}초 / 180초 · 자막과 시연 내용은 직접 확인하세요.'
            else:
                with zipfile.ZipFile(f) as z:
                    names=z.namelist()
                    if sum(x.file_size for x in z.infolist())>256*1024**2:raise ValueError('Inspection size limit')
                    if z.testzip() is not None:raise ValueError('Damaged archive')
                    docs=any(Path(n).name.lower()=='readme.md' for n in names)
                    code=any(n.endswith('.py') for n in names)
                    example=any(n.endswith('cases.json') for n in names)
                    events=set();types=set()
                    for n in names:
                        if Path(n).name!='trace.json':continue
                        record=json.loads(z.read(n))
                        if record.get('mode')!='Deep Agents':continue
                        for row in record.get('rows',[]):
                            calls=[t.get('tool') for t in row.get('tools',[])]
                            if 'read_evidence' not in calls or 'decide' not in calls or calls.index('read_evidence')>=calls.index('decide'):continue
                            if not row.get('reason') or not row.get('input'):continue
                            events.add(json.dumps([row['input'],row['status']],sort_keys=True))
                            types.add(row['status'])
                    ok=docs and code and example and len(events)>=5 and {'draft','silent','hold','rejected'}<=types
                    detail=f"README {'있음' if docs else '미확인'} · 코드 {'있음' if code else '미확인'} · 예제 {'있음' if example else '미확인'} · 프로젝트 형식의 핵심 기록 {len(events)}건. 별도 환경에서 재현 여부도 확인하세요."
            with f.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
            result[ext]=dict(ok=ok,detail=detail,file=f.name,sha256=digest)
        except Exception as e:
            result[ext]=dict(ok=False,detail='자동 판독 불가 · 직접 확인 필요 ('+type(e).__name__+')')
    return result

def render(folder,target):
    checks=measure(folder)
    template=(ROOT/'pack_template.html').read_text(encoding='utf8')
    rows=''
    for ext,r in checks.items():
        rows+=f"""<article><span class="{'pass' if r['ok'] else 'warn'}">{'형식 확인' if r['ok'] else '확인 필요'}</span><b>{ext.upper()}</b><p>{html.escape(r['detail'])}</p><small>{html.escape(r.get('file',''))}</small></article>"""
    target=Path(target);target.mkdir(parents=True,exist_ok=True)
    (target/'checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf8')
    page=target/'check.html'
    page.write_text(template.replace('<!--ROWS-->',rows),encoding='utf8')
    return page
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path,nargs='?')
    p.add_argument('--no-open',action='store_true')
    a=p.parse_args()
    if not a.folder:
        import tkinter as tk
        from tkinter.filedialog import askdirectory
        win=tk.Tk();win.withdraw()
        chosen=askdirectory(title='설명서 PDF, 영상 MP4, 소스 ZIP이 있는 폴더 선택')
        win.destroy()
        if not chosen:raise SystemExit()
        a.folder=Path(chosen)
    page=render(a.folder,ROOT/'runs/packcheck')
    print(page)
    if not a.no_open:webbrowser.open(page.as_uri())

