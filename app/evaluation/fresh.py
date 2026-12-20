"""Predeclared sequential cases. Only the event is passed to the application."""
import json,hashlib,os,sys,tempfile
from pathlib import Path
from demo import ROOT
from review import Ledger
from demo import infer
live='--live' in sys.argv
out=ROOT/'examples'/'fresh'
if not live:
    import importlib.util
    spec=importlib.util.spec_from_file_location('baseline_inbox',out/'baseline/inbox.py')
    baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)
    process=baseline.process
else:
    from inbox import process
out.mkdir(exist_ok=True)
def digest(name):return hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
manifest={n:digest(n) for n in ['fresh.json','inbox.py','demo.py','review.py']}
if not live:
    frozen=json.loads((out/'manifest.json').read_text())['files']
    for name,sha in frozen.items():
        if hashlib.sha256((out/'baseline'/name).read_bytes()).hexdigest()!=sha:raise ValueError(name)
    if manifest['fresh.json']!=frozen['fresh.json']:raise ValueError('Dataset changed')
if live:
    if (out/'manifest.json').exists():raise SystemExit('Use a new copy for a new experiment')
    (out/'manifest.json').write_text(json.dumps(dict(files=manifest,model=os.environ['OPENAI_MODEL'])))
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    for i,c in enumerate(json.loads((ROOT/'fresh.json').read_text(encoding='utf8')),1):
        path=out/f'{i:02}.json'
        def replay(d,log):
            saved=json.loads(path.read_text(encoding='utf8'))
            if d!=saved['input']:raise ValueError('Evidence changed')
            log.extend(saved['tools'])
            return next(t['args'] for t in log if t.get('tool')=='decide')
        r=process(folder,c['event'],infer if live else replay)
        if live:path.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
        if r['status']=='draft':
            db=Ledger(folder/'review.db');db.choose(r['review_id'],'approved');db.close()
        db=Ledger(folder/'review.db')
        approvals=[x[0] for x in db.db.execute("select receipt from drafts where state='approved' order by id")]
        db.close()
        ok=r['status']==c['expected'] and (not c.get('due') or c['due'] in r['review_copy'])
        rows.append(dict(case=i,expected=c['expected'],actual=r['status'],matched=ok,model=r['proposal'],approved=approvals))
        print(i,c['expected'],r['status'],ok,flush=True)
if live:(out/'results.json').write_text(json.dumps(rows,indent=2))
elif rows!=json.loads((out/'results.json').read_text()):raise ValueError('Historical replay differs')
print(sum(x['matched'] for x in rows),len(rows))

