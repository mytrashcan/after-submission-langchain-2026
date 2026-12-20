from pathlib import Path
import hashlib,json,sys,tempfile
from watch import Intake
from general import plan
root=Path(__file__).resolve().parents[1]
base=root/'examples/return_mail'
def read(p):return json.loads(p.read_text(encoding='utf8'))
if '--live' in sys.argv:raise SystemExit('Frozen evidence replay only. Omit --live.')
manifest=read(base/'manifest.json')
original={'general.py':base/'original_general.py','public_agent.py':base/'original_public_agent.py',
          'examples/return_mail/cases.json':base/'cases.json'}
hashes={name:hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest() for name,path in original.items()}
if manifest!=hashes:raise ValueError('Frozen test inputs or baseline changed')
data=read(base/'cases.json')
scores=[]
for i,(profile,expected) in enumerate(data['cases'],1):
    path=base/f'{i}.json'
    def judge(source,who):
        r=read(path)
        assert (r['source'],r['profile'])==(source,who)
        assert {t['tool'] for t in r['tools']}=={'read_notice','read_profile','decide'}
        evidence={t['tool']:t['result'] for t in r['tools'] if t['tool']!='decide'}
        assert evidence==dict(read_notice=source,read_profile=who)
        assert r['tools'][-1]==dict(tool='decide',result=r['decision'])
        return r
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td);Intake(folder)
        event=dict(data['event'],profile=profile)
        row=plan(folder,event,judge)
        assert not row['sent'] and (row['status']!='silent' or not row['steps'])
        repeat=plan(folder,event,lambda *_:sys.exit('Unexpected duplicate call'))
        assert repeat['status']=='silent' and not repeat['sent']
        if expected=='plan':
            # Regression check for this saved Korean answer only, not a semantic grader.
            terms=['5월 8일 17시','이메일','반송 통지 스캔본','전자책 PDF','참가 신청서','개인정보 동의서','저작권 동의서','발송 시각','수신 주소','실패 원인']
            content=row['reason']+' '+' '.join(row['steps'])
            assert all(t in content for t in terms)
        scores.append(row['status']==expected)
        print(i,expected,row['status'],flush=True)
print(sum(scores),len(scores))
