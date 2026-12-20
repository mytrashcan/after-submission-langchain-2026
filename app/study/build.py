"""Generate two offline forms with opposite assistance allocations."""
from pathlib import Path
root=Path(__file__).resolve().parent
src=(root.parent/'다시측정.html').read_text(encoding='utf8')
def swap(start,end,value,s):
    a=s.index(start);b=s.index(end,a)
    return s[:a]+value+s[b:]
for arm in 'AB':
    s=src.replace('다시 측정하기','처음 참여하는 사용자를 위한 체험 '+arm)
    s=s.replace("key='contestRetryV2';","key='study3"+arm+"';const arm='"+arm+"',run=Array.from(crypto.getRandomValues(new Uint8Array(12)),v=>v.toString(16).padStart(2,'0')).join('');")
    s=s.replace('!train&&i%2===0',"!train&&i%2===(arm==='A'?0:1)")
    s=swap('function save()','function intro()','function save(){}\n',s)
    s=swap('try{answers=JSON.parse','</script>','intro()\n',s)
    s=s.replace("el('p','모든 상황은 가상입니다. 실제 접수나 메일 발송은 일어나지 않습니다.');","el('p','참여는 선택입니다. 이미 이 문제를 봤다면 참여하지 마세요. 이름과 연락처는 받지 않습니다. 결과에는 임의 실행번호, 문항, 선택, 시간, 화면 이탈 여부가 들어갑니다. 외부로 자동 전송되지 않습니다. 동의하는 경우에만 마지막에 파일을 저장하고 연구자에게 전달하세요. 공유된 값은 대회 설명서에 집계해 사용할 수 있습니다. 새로고침하면 처음부터 시작합니다.');")
    s=s.replace('아래 버튼으로 결과를 저장한 뒤 채팅에 “재측정 저장했어”라고 알려 주세요. 파일은 자동 전송되지 않습니다.','결과 공유에 동의한다면 아래 파일을 저장해서 체험을 요청한 사람에게 전달해 주세요. 한 번만 참여해 주세요.')
    s=s.replace("'timing-v2-'+Date.now()","'study3-'+arm+'-'+run").replace("version:2,study:'decision-only'","version:3,arm,run")
    s=s.replace("btn('안내로 돌아가기',intro).className='muted'","el('p','참여해 주셔서 감사합니다.')")
    (root/f'체험_{arm}.html').write_text(s,encoding='utf8')

