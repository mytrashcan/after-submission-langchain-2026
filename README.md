![접수 이후 · 정정 공지가 왔습니다. 나도 다시 내야 할까요?](docs/images/cover.svg)

<p align="center">
  <b>공모전 정정·반송 공지를 내 접수 이력과 대조하는 개인 비서</b><br>
  Python 3.12 &nbsp;·&nbsp; LangChain Deep Agents &nbsp;·&nbsp; SQLite
</p>

<p align="center">
  <a href="https://github.com/mytrashcan/after-submission-langchain-2026/archive/refs/heads/main.zip"><b>시연 ZIP 다운로드</b></a>
  &nbsp; · &nbsp; <a href="#demo">실행 방법</a>
  &nbsp; · &nbsp; <a href="#case">실제 정정 사례</a>
  &nbsp; · &nbsp; <a href="#results">검증 결과</a>
  &nbsp; · &nbsp; <a href="app/README.md">상세 가이드</a>
</p>

## 공지 여섯 번, 메일 초안 한 번

동의서를 다시 내라는 공지가 왔습니다. 내 접수번호는 **A-17**입니다. 아직 대상 명단이 없다면 기다립니다. 명단에 내 번호가 뜨면 기한과 접수번호를 넣어 메일을 준비합니다.

![개인 접수 A-17의 검토 화면. 이전 보류 사유, 제출 기한과 동의서 보완 메일 초안을 확인하고 모의 승인하거나 거절할 수 있습니다.](docs/images/review.png)

| 도착한 공지 | 비서의 판단 | 이유 |
| :--- | :--- | :--- |
| [① 일부 참가자에게 보완 요청](app/examples/story-1.json) | **보류** | 대상 명단이 아직 없습니다. |
| [② A-17만 다시 제출](app/examples/story-2.json) | **초안 준비** | 내 접수번호와 일치합니다. |
| [③ 같은 공지 재수신](app/examples/story-3.json) | 알림 생략 | 이미 준비한 초안이 있습니다. |
| [④ 같은 공지를 B-31로 확인](app/examples/story-4.json) | 알림 생략 | 다른 접수번호는 대상에서 제외됩니다. |
| [⑤ 보완 요청 철회](app/examples/story-5.json) | **승인 취소** | 기존 초안의 재저장을 막고, 저장한 사본의 폐기를 안내합니다. |
| [⑥ 늦게 도착한 2차 공지](app/examples/story-6.json) | 알림 생략 | 더 최근에 받은 철회 결정이 유효합니다. |

> **메일은 사용자가 직접 보냅니다.** 모의 승인은 로컬에 기록됩니다. 초안을 저장한 뒤 서명, 첨부 파일, 수신처를 직접 확인하세요.

<a id="demo"></a>

## 1분 만에 시연하기

**기록만 보려면** 저장소 ZIP을 풀고 최상위 폴더의 `START.html`을 여세요. 설치 없이 공지 원문부터 도구 호출과 최종 판단까지 볼 수 있습니다.

**직접 조작하려면** Python 3.12로 아래 시연 중 하나를 실행하세요. 저장된 모델 응답을 사용하므로 API 키와 추가 패키지가 필요 없습니다.

| 해 볼 일 | Windows에서 더블클릭 | macOS · Linux |
| :--- | :--- | :--- |
| A-17 초안을 승인하고 철회하기 | `Replay.cmd` | `python3 -S app/story.py` |
| 반송 서류를 체크하고 메일 저장하기 | `Checklist.cmd` | `python3 -S app/checklist_demo.py` |
| 공지 파일을 분류하고 누락 서류 찾기 | `Triage.cmd` | `python3 -S app/triage_demo.py` |

시연을 마치면 터미널에서 **Ctrl+C**를 누르세요.

<a id="case"></a>

## 실제 사례 · 해커톤 마감이 하루 늘어난 날

| 기존 마감 | 변경 마감 | 예제 폴더에서 발견한 문제 |
| :--- | :--- | :--- |
| 2026. 12. 21. 20시 | **2026. 12. 22. 20시** (한국시간) | 설명서·영상은 초안이고 소스 ZIP은 누락 |

12월 20일, 이 해커톤 운영진이 마감 연장을 공지했습니다. Deep Agents는 공지의 변경표를 가상 참가 이력과 대조하고, 제출 폴더를 열어 남은 작업을 준비표로 만들었습니다.

모델은 새 마감을 정확히 짚었습니다. 앱은 원문에 두 날짜가 함께 있어 **일정 파일 저장을 보류**했습니다. 잘못된 날짜를 달력에 넣지 않도록 사용자가 원문에서 최종 기한을 확인하는 단계입니다.

[운영진 공지](https://aifactory.space/ko/competitions/9326/posts/notice/272) · [입력한 변경표](app/examples/extension/notice272.txt) · [모델 응답과 도구 호출](app/examples/extension/notice272.json) · [재현 시험](app/tests/test_extension.py)

<a id="results"></a>

## 검증 결과

| 확인한 항목 | 결과 | 범위 |
| :--- | ---: | :--- |
| [자동 시험](app/tests/) | **73건 통과** | 중복 처리, 승인·철회, 메일·일정 저장 등 |
| [별도 가상 사례의 최초 판단](app/examples/fresh/results.json) | **11 / 12** | 마감 연장을 중복으로 오판한 사례 1건 |
| [수정 후 기한 변경 재시험](app/evaluation/deadline_check.py) | **2 / 2** | 연장·단축을 따로 재현해 이전 승인 해제 확인 |
| [시연 10건의 모델 사용량](app/token_summary.py) | **115,659토큰** | 2건은 모델 호출 생략, 입력 캐시 적중률 83.2% |

<details>
<summary><b>검증 명령과 비용 계산 근거</b></summary>

저장소 최상위 폴더에서 시작합니다. 다음 두 검사는 Python 표준 라이브러리만 사용합니다.

```sh
cd app
python -S -m tests.test_extension
python -S token_summary.py
```

전체 검사는 같은 `app` 폴더에서 가상환경을 만든 뒤 실행합니다. 자동 시험, 저장된 판단 재생, 데이터베이스 검증을 포함합니다.

**Windows · PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe preflight.py
```

**macOS · Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python preflight.py
```

시연 기록은 모델 응답 29개, 입력 107,367토큰, 출력 8,292토큰입니다. 기록 당시 공개 단가로 환산한 10건의 추정 비용은 **US$0.00795~0.01589**입니다. 산식과 측정 한계는 [상세 가이드](app/README.md)에 있습니다.

</details>

<details>
<summary><b>내 공지로 실행하기</b></summary>

[모델과 접수 이력 설정](app/README.md)을 마친 뒤 Windows에서 `Watch-Notices.cmd`를 실행하고, `app/runs/inbox/incoming/`에 공지 파일을 넣으세요. 메일, HTML, PDF, 텍스트 파일을 지원합니다.

실시간 판단에는 호출 비용이 발생합니다. 공지와 접수 정보, 파일명이 모델 제공자에게 전달되므로 개인정보를 가려 주세요.

</details>

<details>
<summary><b>코드와 실행 기록 찾아보기</b></summary>

| 경로 | 내용 |
| :--- | :--- |
| [app](app/) | 공지 처리, 검토 화면, 메일·일정 저장 |
| [app/evaluation](app/evaluation/) | 기한 정정, 연속 공지, 개인화와 사용성 평가 |
| [app/examples](app/examples/) | 가상 접수 이력, 실제 공지 발췌와 모델 응답 |
| [app/runs](app/runs/) | 재현용 실행 기록과 검토 DB |
| [app/study](app/study/) | 사용성 실험과 분석 방법 |
| [app/tests](app/tests/) | 자동 시험 |

</details>

---

[상세 사용법과 한계](app/README.md) · [검증 안내](app/검증안내.txt) · [시연 영상 자막](app/output/narration.srt)
