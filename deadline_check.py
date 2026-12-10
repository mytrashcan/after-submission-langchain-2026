"""Retest the observed deadline failure and a new earlier-deadline example."""
import json,sys,tempfile
from pathlib import Path
from demo import ROOT,infer
from inbox import process
from review import Ledger
live='--live' in sys.argv
out=ROOT/'examples/deadline'
out.mkdir(exist_ok=True)
old=json.loads((ROOT/'fresh.json').read_text(encoding='utf8'))
pairs=[(old[3]['event'],old[4]['event'],'12월 28일 10시')]
a=dict(receipt=dict(id='E-92',type='개인',form='v1'),source='공식',revision=1,notice='개인 접수자는 동의서 v2를 12월 29일 오후 5시까지 이메일로 제출하세요.')
pairs.append((a,dict(a,revision=2,notice='마감 단축 안내입니다. 개인 접수자의 동의서 v2 이메일 제출은 12월 27일 정오에 마감합니다. 과거 안내의 12월 29일 오후 5시는 무효입니다.'),'12월 27일 정오'))
for n,(a,b,due) in enumerate(pairs):
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for j,event in enumerate([a,b]):
            path=out/f'{n}-{j}.json'
            def replay(d,log):
                record=json.loads(path.read_text(encoding='utf8'))
                assert d==record['input']
                log.extend(record['tools'])
                return next(t['args'] for t in log if t.get('tool')=='decide')
            row=process(folder,event,infer if live and not path.exists() else replay)
            if live and not path.exists():path.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf8')
            print(n,j,row['proposal'],row['status'],flush=True)
            if j==0:
                previous=row['review_id']
                db=Ledger(folder/'review.db');db.choose(previous,'approved');db.close()
            else:
                db=Ledger(folder/'review.db')
                assert list(db.db.execute('select state from drafts order by id'))==[('cancelled',),('pending',)]
                assert due in row['review_copy']
                try:db.export(previous)
                except ValueError:pass
                else:raise AssertionError('Stale export')
                db.close()

