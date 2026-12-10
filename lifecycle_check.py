"""Verify both the visible decision and the latest draft state after every event."""
from pathlib import Path
import hashlib,json,sys,tempfile
from demo import ROOT,infer
from inbox import process
from review import Ledger
base=ROOT/'examples/lifecycle'
base.mkdir(exist_ok=True)
live='--live' in sys.argv
hashes={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['lifecycle_cases.json','inbox.py','demo.py','review.py']}
manifest=base/'manifest.json'
if not manifest.exists() and live:manifest.write_text(json.dumps(hashes,indent=2))
original={n:hashlib.sha256((base/'original'/n).read_bytes()).hexdigest() for n in hashes}
if json.loads(manifest.read_text())!=original or hashes['lifecycle_cases.json']!=original['lifecycle_cases.json']:raise ValueError('Original source or expectations changed')
results=[]
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    for i,c in enumerate(json.loads((ROOT/'lifecycle_cases.json').read_text(encoding='utf8')),1):
        path=base/f'{i}.json'
        def replay(d,log):
            saved=json.loads(path.read_text(encoding='utf8'))
            if saved['input']!=d:raise ValueError('Evidence changed')
            log.extend(saved['tools'])
            return next(t['args'] for t in log if t.get('tool')=='decide')
        row=process(folder,c['event'],infer if live and not path.exists() else replay)
        if live and not path.exists():path.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf8')
        db=Ledger(folder/'review.db')
        if c['choice'] and row['status']=='draft':
            db.choose(row['review_id'],{'approve':'approved','reject':'rejected'}[c['choice']])
        states=[s for s, in db.db.execute('select state from drafts order by id')]
        db.close()
        ok=bool(row['status']==c['expected'] and states and states[-1]==c['state'] and not any(s in ('pending','approved') for s in states[:-1]))
        results.append(dict(event=i,proposal=row['proposal'],relation=row['relation'],actual=row['status'],states=states,passed=ok))
        print(results[-1],flush=True)
if live:(base/'results.json').write_text(json.dumps(results,indent=2))
elif results!=json.loads((base/'results.json').read_text()):raise ValueError('Replay mismatch')
print(sum(x['passed'] for x in results),len(results))

