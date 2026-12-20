"""One historical public notice plus a clearly labelled synthetic follow-up."""
import json,sqlite3,tempfile,sys
from pathlib import Path
from watch import Intake
from general import plan,finish
from desk import saved_profiles,page
from public_agent import assess
ROOT=Path(__file__).resolve().parents[1]
def run(folder,live=False):
    original=json.loads((ROOT/'examples/public/1-1.json').read_text(encoding='utf8'))
    source=original['source']
    event=dict(mode='general',id=source['title'],revision=1,source='공식',date=source['date'],notice=source['notice'],profile=original['profile'])
    def first(s,p):
        assert p==original['profile'] and all(source[k]==v for k,v in s.items())
        return original
    assert plan(folder,event,first)['status']=='plan'
    finish(folder,1,'자막을 고친 최종 영상을 다시 제출하고 접수 확인도 마쳤습니다. 더 수정할 내용은 없습니다.')
    prior=saved_profiles(folder)['general'][event['id']]
    second=dict(event,revision=prior['revision'],date='2026-09-23',profile=prior['profile'],notice='가상 후속 공지입니다. 9월 30일까지 수정본을 낼 수 있습니다. 이미 제출했고 더 고칠 내용이 없다면 추가 제출은 필요 없습니다.')
    path=ROOT/'examples/public/followup.json'
    def follow(s,p):
        if live and not path.exists():path.write_text(json.dumps(assess(s,p),ensure_ascii=False,indent=2),encoding='utf8')
        saved=json.loads(path.read_text(encoding='utf8'))
        assert saved['source']==s and saved['profile']==p
        return saved
    row=plan(folder,second,follow)
    assert row['status']=='silent',row['status']
    assert '할 일 1건' not in page(folder,'test')
    print('PASS official notice -> prepare -> recorded completion -> synthetic follow-up -> silent')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:run(Intake(tmp).folder,'--live' in sys.argv)

