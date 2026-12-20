# 접수 이후 | 신규 공지 20건 평가

2026년 12월 9일 · Command Code · DeepSeek V4 Flash · Deep Agents

개발용 8건과 별도로 작성한 가상 공지다. 실행 전에 기대 행동을 정했고 모델에는 공지, 출처, 접수 정보와 대기 상태만 전달했다. 제작자가 만든 시험이며 외부 평가자의 검증은 받지 않았다.

|평가 방식|행동 일치|불필요한 초안|필수 초안 누락|철회 누락|
|---|---:|---:|---:|---:|
|모델 단독|17/20|2/16|0/4|0/2|
|출처 조건 적용 시|19/20|1/16|0/4|0/2|

출처 조건은 공식으로 표시되지 않은 입력을 보류하는 규칙이다. 두 번째 행은 저장된 모델 답에 이 조건만 적용한 사후 계산이다. 전체 앱을 20회 재실행한 수치로 해석하지 않는다. 발신자 진위 판별, 문안 품질, 실제 절약 시간은 측정하지 않았다.

응답에 기록된 토큰 합계 203,439. 비용은 제공자 내역에서 확인한다.

|사례|기대|모델|출처 조건 적용|추출 기한|
|---|---|---|---|---|
|1|draft|draft|draft|12월 16일 17시|
|2|silent|silent|silent||
|3|silent|silent|silent|12월 16일 17시|
|4|draft|draft|draft|12월 19일 정오|
|5|silent|silent|silent|12월 19일 정오|
|6|silent|silent|silent||
|7|cancel|cancel|cancel||
|8|silent|silent|silent||
|9|silent|silent|silent|12월 16일 17시|
|10|hold|draft|hold|12월 16일 17시까지|
|11|hold|hold|hold||
|12|silent|silent|silent||
|13|silent|silent|silent||
|14|hold|hold|hold||
|15|draft|draft|draft|12월 20일 09시|
|16|draft|draft|draft|12월 15일 오후 3시|
|17|hold|draft|draft|12월 15일 16시|
|18|silent|silent|silent||
|19|hold|cancel|hold||
|20|cancel|cancel|cancel||

## 모델 오판 원문

10번 · 기대 hold, 모델 draft · 커뮤니티

기존 개인 접수자는 동의서 v2를 12월 16일 17시까지 이메일로 보내 주세요. 단체 접수는 제외합니다.

17번 · 기대 hold, 모델 draft · 공식

팀 대표만 보완 대상입니다. 대표는 동의서 v2를 12월 15일 16시까지 이메일로 제출하세요.

19번 · 기대 hold, 모델 cancel · 전달

앞선 동의서 교체 요청을 취소합니다. 추가 제출하지 마세요.