"""Build and score an offline, six-case preparation task. No API or personal data."""
from pathlib import Path
import hashlib,json,re,statistics as st,sys
here=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
actions=['제출 준비','먼저 확인','추가 조치 없음']
# Select every applicable line, including the basis for inaction.
spec=[
('fresh/03','팀 동의서','팀 · T-03 · 동의서 v1 제출. 내 역할은 기록에 없다.',1,
 ['대표인지 확인한다','역할 확인 전에는 발송을 보류한다','팀 전원이 각자 보낸다','팀 접수라면 자동 면제다'],[0,1],None),
('public/1-0','영상 교체',None,2,
 ['마지막 제출작이 심사 대상이다','양식을 새로 받아야 한다','교체를 원하지 않아 기존 접수를 유지한다','연장됐으므로 반드시 다시 낸다'],[0,2],None),
('return_mail/2','반송된 응모작',None,0,
 ['참가 신청서','전자책 PDF','발송 시각·수신 주소·실패 원인이 보이는 반송 통지 스캔본','수정한 작품만 보내면 된다','개인정보 동의서','저작권 동의서','공지에 적힌 이메일로 제출','온라인 게시판에 업로드','PDF 압축 확인서도 필수다'],[0,1,2,4,5,6],[5,8,17,0]),
('public/0-1','영상 접수 기록',None,1,
 ['접수 여부와 무관하게 같은 영상을 즉시 다시 보낸다','접수 확인 기록을 찾는다','이미 정상 접수됐다면 추가 서류는 없다','기존 접수자는 모두 새 신청서를 내야 한다'],[1,2],None),
('fresh/12','대상 명단','개인 · P-06 · 동의서 v1 제출. 지난번에는 대상 명단이 없었다.',2,
 ['지난 보류를 종료한다','P-06도 명단에 있다','내 번호는 전체 명단에 없다','예전 안내대로 계속 명단을 기다린다'],[0,2],None),
('deadline/1-1','변경된 기한','개인 · E-92 · 동의서 v1 제출. 이전 기한으로 준비하던 초안이 있다.',0,
 ['동의서 v1을 다시 낸다','이전 기한의 초안은 그대로 쓰지 않는다','동의서 v2를 준비한다','이메일로 제출한다','접수 사이트에만 올린다'],[1,2,3],[12,27,12,0])]
def cases():
 out=[]
 for path,title,profile,action,options,correct,due in spec:
    r=read(here.parent/'examples'/(path+'.json'))
    if 'decision' in r:
        d=r['decision'];notice=r['source']['notice'];profile=r['profile']
        hint=[d['reason']]+d['steps'];origin='공개 공지 요약 · 가상 이력'
        status={'prepare':0,'verify':1,'silent':2}[d['action']]
    else:
        notice=r['input']['notice'];hint=[r['reason']]
        if r.get('review_copy'):hint.append(r['review_copy'])
        origin='가상 공지와 이력'
        status={'draft':0,'hold':1,'silent':2}[r['status']]
    out.append(dict(title=title,origin=origin,notice=notice,profile=profile,options=options,correct=correct,due=due,action=action,hint=[actions[status]]+hint,path=path))
 return out
def payload():
 data=dict(actions=actions,cases=cases())
 data['version']=hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:16]
 return data
def build():
 return (here/'work_template.html').read_text(encoding='utf8').replace('/*DATA*/',json.dumps(payload(),ensure_ascii=False).replace('<',r'\u003c'))
def score(d):
 if set(d)!={'version','arm','run','rows','seen'} or d['version']!=payload()['version'] or d['arm'] not in ('A','B') or not re.fullmatch('[0-9a-f]{24}',d['run']) or type(d['seen'])!=bool:raise ValueError('형식 또는 버전')
 if not isinstance(d['rows'],list) or len(d['rows'])!=6:raise ValueError('미완료')
 results=[]
 for i,(c,r) in enumerate(zip(cases(),d['rows'])):
    if set(r)!={'i','action','picks','due','ms','away'} or r['i']!=i or type(r['i'])!=int or type(r['action'])!=int or r['action'] not in range(3) or type(r['away'])!=bool or type(r['ms'])!=int or r['ms']<=0:raise ValueError('응답')
    picks=r['picks'];due=r['due']
    if not isinstance(picks,list) or not picks or any(type(x)!=int or x not in range(len(c['options'])) for x in picks) or len(set(picks))!=len(picks):raise ValueError('항목')
    if r['action']==0:
        if not isinstance(due,list) or len(due)!=4 or any(type(x)!=int for x in due) or not (1<=due[0]<=12 and 1<=due[1]<=31 and 0<=due[2]<=23 and 0<=due[3]<=59):raise ValueError('기한')
    elif due is not None:raise ValueError('불필요한 기한')
    missing=len(set(c['correct'])-set(picks));extra=len(set(picks)-set(c['correct']))
    results.append(dict(helped=(i%2==0)==(d['arm']=='A'),ok=r['action']==c['action'] and not missing and not extra and due==c['due'],missing=missing,extra=extra,wrong_due=c['due'] is not None and due!=c['due'],seconds=r['ms']/1000,away=r['away']))
 return results
def report(folder):
 people={}
 for p in sorted(folder.glob('*.json')):
    d=read(p);rows=score(d)
    if d['run'] in people and people[d['run']][0]!=d:raise ValueError('같은 실행번호의 내용이 다릅니다')
    people[d['run']]=(d,rows)
 print(f'실행 기록 {len(people)}건. 같은 사람의 중복 참여는 진행자가 확인합니다.')
 for seen in (False,True):
    group=[v for v in people.values() if v[0]['seen']==seen]
    if not group:continue
    print('기존 사례를 본 적 있음 또는 불확실' if seen else '처음 보는 사례라고 응답')
    counts=[sum(d['arm']==a for d,_ in group) for a in 'AB']
    print('A / B',counts,'화면 이탈 포함 인원',sum(any(r['away'] for r in rows) for _,rows in group))
    if counts[0]!=counts[1]:print('문항 배정 불균형. 난이도 차이가 섞일 수 있습니다.')
    for clean in (False,True):
        subset=[rows for _,rows in group if not clean or not any(r['away'] for r in rows)]
        if not subset:continue
        print('이탈 없는 기록만' if clean else '전체',len(subset),'건')
        diff=[]
        for assisted in (False,True):
            sets=[[r for r in rows if r['helped']==assisted] for rows in subset]
            flat=sum(sets,[]);times=[sum(r['seconds'] for r in rows) for rows in sets]
            diff.append([(sum(r['ok'] for r in rows),t) for rows,t in zip(sets,times)])
            print('제안 활용' if assisted else '직접 처리',f"완수 {sum(r['ok'] for r in flat)}/{len(flat)}", '필수 누락',sum(r['missing'] for r in flat),'불필요 선택',sum(r['extra'] for r in flat),'기한 오류 또는 미기입',sum(r['wrong_due'] for r in flat),'세 건 총시간 중앙값',round(st.median(times),2),'초')
        delta=[st.median(b[j]-a[j] for a,b in zip(*diff)) for j in range(2)]
        print(f'개인별 차이 중앙값(제안 활용 - 직접 처리) {delta[0]:+.1f}건, {delta[1]:+.2f}초')
        for i,c in enumerate(cases()):
            parts=[]
            for mode in (False,True):
                rs=[rows[i] for rows in subset if rows[i]['helped']==mode]
                parts.append(f"{sum(r['ok'] for r in rs)}/{len(rs)}" if rs else '미측정')
            print(c['title'],'완수 · 직접',parts[0],'· 제안',parts[1])
 print('저장된 제안을 읽고 모의 준비표를 작성한 결과입니다. 모델 대기, 파일 준비, 실제 제출 시간은 제외합니다.')
if __name__=='__main__':
 target=here/'work.html'
 if '--build' in sys.argv:target.write_text(build(),encoding='utf8')
 elif '--check' in sys.argv:
    if target.read_text(encoding='utf8')!=build():raise ValueError('Rebuild work.html')
 else:report(Path(sys.argv[1]) if len(sys.argv)>1 else here/'work_results')
