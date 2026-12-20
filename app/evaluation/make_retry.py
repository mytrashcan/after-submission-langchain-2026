import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
cases=json.loads((root/'retry_cases.json').read_text(encoding='utf8'))
notes=['팀으로 신청했고 옛 양식만 냈으니 새 양식을 보낼 메일이 필요합니다.',
'이미 새 양식으로 제출했으므로 더 할 일이 없습니다.',
'단체 채팅에서 들은 이야기라 주최 측 확인이 필요합니다.',
'주최 측이 요청을 취소했습니다. 준비한 메일을 보내지 않도록 초안을 취소합니다.',
'개인으로 신청했으므로 팀 대상 공지가 적용되지 않습니다.',
'본인이 대상인지 아직 알 수 없습니다. 명단을 확인해야 합니다.',
'이전 요청이 철회됐으므로 준비한 메일을 취소합니다.',
'이미 접수한 개인도 새 양식을 내야 합니다. 보완 메일을 준비합니다.']
for i,c in enumerate(cases):
    r=json.loads((root/'runs/retry-v2'/f'{i}.json').read_text(encoding='utf8'))
    c.extend([notes[i],r['action'],r['reason']])
html=(root/'retry_template.html').read_text(encoding='utf8').replace('/*CASES*/[]',json.dumps(cases,ensure_ascii=False).replace('<',r'\u003c'))
(root/'다시측정.html').write_text(html,encoding='utf8')

