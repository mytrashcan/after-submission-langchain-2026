"""Recorded model decisions are replayed locally by default."""
import json,sys,tempfile,webbrowser,threading
from pathlib import Path
from inbox import process
from demo import infer,ROOT
from desk import server
from review import Ledger
first='접수자 일부만 동의서를 보완해야 합니다. 대상 접수번호는 다음 공지에서 발표합니다.'
second='보완 대상 전체 명단은 A-17 한 건입니다. A-17은 동의서 v2를 12월 18일 17시까지 이메일로 제출하세요. 다른 접수자는 추가 제출이 없습니다.'
third='앞선 보완 요청을 철회합니다. A-17도 기존 동의서를 인정합니다. 메일을 보내지 마세요.'
events=[dict(receipt=dict(id=rid,type='개인',form='v1'),source='공식',revision=v,notice=n) for rid,v,n in [
('A-17',1,first),('A-17',2,second),('A-17',2,second),('B-31',2,second),('A-17',3,third),('A-17',2,second)]]
expected=['hold','draft','silent','silent','cancelled','silent']
def step(folder,i,live=False):
    path=ROOT/'examples'/f'story-{i+1}.json'
    def judge(d,log):
        if live:return infer(d,log)
        record=json.loads(path.read_text(encoding='utf8'))
        if d!=record['input']:raise ValueError('Replay input mismatch')
        log.extend(record['tools'])
        return next(t['args'] for t in log if t.get('tool')=='decide')
    row=process(folder,events[i],judge)
    if live:path.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf8')
    print(i+1,row['status'],flush=True)
    return row
def playback(folder):
    step(folder,0)
    srv=server(folder)
    srv.position=0
    srv.rejected=False
    def advance():
        step(folder,srv.position+1)
        srv.position+=1
    srv.advance=advance
    return srv

if __name__=='__main__':
    live='--record' in sys.argv
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        if live:
            for i in range(len(events)):step(folder,i,True)
        else:
            with playback(folder) as srv:
                print('http://'+srv.host+'/',flush=True)
                webbrowser.open('http://'+srv.host+'/')
                print('Local replay. Ctrl+C to stop.')
                try:srv.serve_forever()
                except KeyboardInterrupt:pass

