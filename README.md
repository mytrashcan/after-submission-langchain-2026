# 접수 이후

공모전 접수 뒤 도착한 정정·반송 공지를 내 접수 이력과 대조하는 개인 비서입니다. 준비할 서류와 회신 초안을 보여 주고, 이미 처리한 공지는 기록만 남깁니다.

**2026 LangChain Personal Agent Hackathon** · Python 3.12 · Deep Agents · SQLite

## 1분 안에 확인하기

저장소를 내려받아 압축을 풀고 **START.html**을 브라우저에서 여세요. 설치 없이 공지 원문, 모델의 도구 호출, 최종 처리와 근거를 볼 수 있습니다.

| 확인할 내용 | Windows | macOS · Linux |
| --- | --- | --- |
| 명단 발표 전 보류, 개인·팀 구분, 승인과 철회 | `Replay.cmd` | `python3 -S app/story.py` |
| 반송 서류 준비표와 미발송 메일 초안 | `Checklist.cmd` | `python3 -S app/checklist_demo.py` |
| 공지 파일 분류, 누락 파일 확인, 일정 저장 | `Triage.cmd` | `python3 -S app/triage_demo.py` |

세 시연은 Python 3.12 표준 라이브러리와 저장된 모델 응답으로 동작합니다. 실행 중인 창에서 Ctrl+C를 누르면 종료됩니다.

## 실제 사례 · 하루 늦춰진 제출 마감

[운영진의 마감 연장 공지](https://aifactory.space/ko/competitions/9326/posts/notice/272)에서 이 대회의 제출 시각이 12월 21일에서 **12월 22일 오후 8시**로 변경됐습니다. 모델은 변경표를 가상 접수 이력과 대조해 새 마감과 예제 폴더의 소스 ZIP 누락을 짚었습니다. 앱은 두 날짜가 섞인 일정의 자동 저장을 보류했습니다.

[공지 발췌](app/examples/extension/notice272.txt) · [도구 호출과 모델 응답](app/examples/extension/notice272.json) · [재현 시험](app/tests/test_extension.py)

## 실행과 검증

아래 명령은 저장소 최상위 폴더에서 시작합니다. 첫 두 검사는 외부 패키지나 API 키 없이 실행됩니다.

```sh
cd app
python -S -m tests.test_extension
python -S token_summary.py
```

전체 검사에는 별도 패키지가 필요합니다. 위와 같은 `app` 폴더에서 실행하세요.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe preflight.py
```

macOS와 Linux에서는 `.venv/bin/python`을 사용합니다. 전체 검사는 자동 시험 73개와 기록 재생, 데이터베이스 검증을 포함합니다. 별도 가상 사례 12건의 최초 판단은 11건이 일치했습니다. 이후 수정한 기한 변경 사례는 따로 재시험했습니다.

실제 공지를 처리하려면 [설치와 모델 설정](app/README.md)을 먼저 확인하세요. Windows에서 `Watch-Notices.cmd`를 실행하면 `app/runs/inbox/incoming/`을 감시합니다. 모델 제공자에게 공지와 접수 정보, 파일명이 전달되며 호출 비용이 발생합니다. 개인정보를 가린 파일을 사용하세요. 메일은 사용자가 검토해 직접 보냅니다.

## 코드와 기록

| 경로 | 내용 |
| --- | --- |
| [app](app/) | 공지 처리, 검토 화면, 메일·일정 저장과 실행 도구 |
| [app/tests](app/tests/) | 자동 시험 |
| [app/evaluation](app/evaluation/) | 기한 정정, 연속 공지, 개인화 및 사용성 평가 |
| [app/examples](app/examples/) | 가상 이력, 실제 공지 발췌, 모델 응답 |
| [app/runs](app/runs/) | 재현에 필요한 선별 기록과 검토 DB |
| [app/study](app/study/) | 사용성 실험과 분석 방법 |

[상세 사용법과 한계](app/README.md) · [검증 안내](app/검증안내.txt) · [시연 영상 자막](app/output/narration.srt)
