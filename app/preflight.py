"""Offline checks only. No external API calls."""
from pathlib import Path
import json,sys,subprocess,sqlite3
root=Path(__file__).resolve().parent
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
    print('PASS',msg)
subprocess.run([sys.executable,'-m','unittest','-q'],cwd=root,check=True)
folder=root/'runs/20261209T012216186273Z'
trace=json.loads((folder/'trace.json').read_text(encoding='utf8'))
rows=trace['rows']
check(trace['mode']=='Deep Agents' and len(rows)>=5,'live trace coverage')
check({'draft','silent','hold','rejected','cancelled'}<={r['status'] for r in rows},'action coverage')
check(all([t.get('tool') for t in r['tools']][:2]==['read_evidence','decide'] and not r['sent'] for r in rows),'evidence and control')
db=sqlite3.connect((folder/'review.db').as_uri()+'?mode=ro',uri=True)
check(db.execute('pragma integrity_check').fetchone()[0]=='ok','review database')
db.close()
evaluation=root/'runs/eval-20261209T012347Z'
check(all((evaluation/f'{i:02}.json').is_file() for i in range(1,21)),'20 model records')
check((root/'시간비교.html').exists(),'timing study ready')
for script in ['return_check.py','return_report.py','lifecycle_check.py','lifecycle_report.py','fresh.py','deadline_check.py','public_agent.py','study_summary.py','memory_demo.py']:
    command = [script] if script == 'public_agent.py' else ['-m', 'evaluation.' + Path(script).stem]
    subprocess.run([sys.executable, *command], cwd=root, check=True)
print('Offline verification complete.')

