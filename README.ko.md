<div align="center">

# 🧪 sandbox-eval

**GitHub 저장소를 내 PC의 격리된 컨테이너에서 직접 설치·실행해 보고<br>판정 · 사용법 · 스크린샷으로 남기는 Claude 스킬**

![version](https://img.shields.io/badge/version-v0.1-blue)
![python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![runtime](https://img.shields.io/badge/runtime-Podman%20%7C%20nerdctl%20%7C%20Docker-892CA0?logo=podman&logoColor=white)
![deps](https://img.shields.io/badge/dependencies-stdlib%20only-success)
![claude](https://img.shields.io/badge/Claude%20Code-skill-D97757)
![license](https://img.shields.io/badge/license-Apache--2.0-blue)

[English](README.md) · 한국어

[빠른 시작](#-빠른-시작) · [스킬로 쓰기](#-claude-스킬로-쓰기) · [결과물](#-결과물) · [동작 방식](#-동작-방식) · [문서](#-문서) · [소개 페이지](https://spro1.github.io/sandbox-eval/)

</div>

<table>
<tr>
<td width="50%"><img src="docs/assets/report-verified.png" alt="verified 판정 요약 페이지"></td>
<td width="50%"><img src="docs/assets/report-isolation.png" alt="격리 시험 요약 페이지"></td>
</tr>
<tr>
<td align="center"><sub>통과한 평가 · <a href="examples/python-tabulate@268615a">python-tabulate</a></sub></td>
<td align="center"><sub>격리 시험: 탈출 시도가 모두 막힘 · <a href="examples/isolation-check@eef317a">isolation-check</a></sub></td>
</tr>
</table>

## ✨ 무엇을 보장하나

| | |
| --- | --- |
| ✅ **직접 돌려 본 것만 "검증됨"** | 판정은 계획에 적은 기대 결과(`expect`)로만 계산합니다. 사용법 문서에는 실제로 통과한 명령만 실립니다. |
| 🔒 **악성 저장소여도 호스트는 안전** | 비루트, capability 전부 제거, 읽기 전용 루트, 자원 제한을 겁니다. 설치 단계는 허용한 도메인으로만 나가고, 실행 단계는 기본적으로 네트워크가 끊깁니다. |
| 🧹 **호스트에는 결과 폴더만** | 저장소는 컨테이너 안에서만 받고 실행합니다. 끝나면 컨테이너·볼륨·네트워크를 지우고, 남은 것이 없는지 다시 확인합니다. |
| 🙋 **사람이 승인한 것만 실행** | Claude가 계획을 보여 주고 멈춥니다. 외부망 허용이나 `curl \| sh` 같은 위험 항목은 하나씩 따로 승인해야 합니다. |

> [!NOTE]
> 실행기 출력과 생성 파일(`report.html`, `usage.md`)은 영어입니다. 영문 문서가 기준이고, 한국어 문서는 번역본입니다.

> [!NOTE]
> 악성 여부를 판정하는 보안 진단 도구는 아닙니다. 성능 벤치마크도 하지 않습니다. 목적은 "이 도구를 직접 써 봤다"고 말할 근거를 남기는 것입니다.

## 🚀 빠른 시작

**필요한 것**: Python 3.10+ (표준 라이브러리만 사용), 컨테이너 런타임 하나 (Podman · nerdctl · Docker), 디스크 약 3GB

```sh
git clone https://github.com/spro1/sandbox-eval.git && cd sandbox-eval

scripts/sbx detect                                  # 런타임 확인
scripts/sbx run tests/e2e_cowsay.json --open        # 예제 평가 (첫 실행은 이미지 빌드로 몇 분)
```

```
[pass   ] _fetch (0.9s)
[pass   ] install (2.4s)
[pass   ] hello (0.2s)
[pass   ] dragon (0.1s)

verdict: verified
results: /Users/<나>/sandbox-eval-results/cowsay@eef317a
summary: /Users/<나>/sandbox-eval-results/cowsay@eef317a/report.html   ← 브라우저로 자동으로 열림
```

## 🤖 Claude 스킬로 쓰기

Claude Code 플러그인으로 설치합니다(Claude Code 2.1.275 이상).

```
/plugin install sandbox-eval --marketplace spro1/sandbox-eval
```

두 단계로 나눠 설치할 수도 있습니다. 이전 버전과 셸(`claude plugin …`)에서도 됩니다.

```
/plugin marketplace add spro1/sandbox-eval
/plugin install sandbox-eval@sandbox-eval
```

개발할 때는 내 클론을 로컬 마켓플레이스로 추가합니다. 그러면 플러그인이 작업 사본을 바로 읽습니다.

```sh
claude plugin marketplace add "$PWD" && claude plugin install sandbox-eval@sandbox-eval
```

그다음 저장소 주소만 주면 됩니다.

```
> https://github.com/sindresorhus/slugify-cli 이거 샌드박스에서 직접 돌려보고 검증해줘
```

```mermaid
sequenceDiagram
    actor U as 사용자
    participant C as Claude
    participant S as sbx (샌드박스)
    U->>C: 저장소 주소 + "검증해줘"
    C->>C: gh api로 매니페스트·README 읽기<br/>plan.json 작성 · sbx validate
    C-->>U: 계획 표 (명령 · 기대 결과 · 네트워크) + 위험 항목 질문
    U->>C: "진행"
    C->>S: sbx run --open
    S-->>U: report.html 자동으로 열림
    C-->>U: 판정 · 단계별 결과 · 실패 원인 · 결과 폴더 경로
```

실제 대화는 [스킬 사용 예시](docs/ko/skill-examples.md)에 있습니다.

**Claude 스킬 자체를 평가하려면?** 샌드박스 안에서 별도의 Claude Code가 내 구독으로 그 스킬을 써 보고, 실행 중에는 `api.anthropic.com`에만 닿습니다. [Claude 스킬 평가하기](docs/ko/usage.md#7-claude-스킬-평가하기)와 [예시 결과](examples/claude-skill-internal-comms@e4bb5d9/usage.md)를 보세요. 위험 항목 질문, 실패 보고, 비공개 저장소 처리도 함께 보여 줍니다.

## 📦 결과물

어느 폴더에서 실행하든 결과는 한 곳에 모입니다.

```
~/sandbox-eval-results/cowsay@eef317a/
├── report.html        요약 페이지: 판정 · 단계 표 · 스크린샷 · 실패 출력
├── usage.md           실제로 통과한 명령만 담은 사용법
├── shots/             스크린샷: 터미널, 웹 페이지, Claude 세션
├── report.json        판정과 단계별 결과 (기계가 읽는 본체)
├── plan.json          실행한 계획
└── logs/              steps.jsonl · proxy.log · run.json
```

<table>
<tr>
<td width="33%"><img src="examples/express-auth@43fca52/shots/02-long-output.raw.png" alt="터미널 캡처"></td>
<td width="33%"><img src="examples/claude-skill-internal-comms@e4bb5d9/shots/02-use-skill.raw.png" alt="Claude 세션 캡처"></td>
<td width="33%"><img src="examples/express-auth@43fca52/shots/01-auth-example.p2.raw.png" alt="웹 UI 캡처"></td>
</tr>
<tr>
<td align="center"><sub><b>터미널</b> · 긴 출력은 접어서</sub></td>
<td align="center"><sub><b>Claude 세션</b> · 스킬을 골라 사용</sub></td>
<td align="center"><sub><b>웹 UI</b> · 실제 브라우저로 로그인</sub></td>
</tr>
</table>

| 판정 | 조건 | 소개할 때 쓸 수 있는 표현 |
| --- | --- | --- |
| 🟢 `verified` | 설치와 시연 단계 모두 통과 | "직접 실행해 확인" |
| 🟡 `partial` | 설치는 통과, 시연 일부만 통과 | 통과한 기능에 한해 "직접 확인" |
| 🔴 `failed` | 설치 실패, 또는 시연 전부 실패 | 소개하지 않거나 "설치 실패" 사실만 |
| ⚪ `unverified` | API 키 · GPU · Docker 필요 등으로 실행하지 않음 | "공식 문서 기준"으로만 |

자세한 내용은 [결과물과 판정](docs/ko/output.md)에 있습니다.

## 🔧 동작 방식

```mermaid
flowchart TB
    host["💻 호스트 · sbx 실행기"]
    subgraph zone["격리 영역 · 컨테이너 런타임"]
        box["📦 샌드박스<br/>비루트 · 읽기 전용 · 자원 제한"]
        proxy["🚦 허용 목록 프록시"]
        cap["📸 캡처<br/>네트워크 없음, 웹 앱은 내부망만"]
    end
    reg[("🌐 npm · PyPI · GitHub")]
    out[["📁 ~/sandbox-eval-results"]]
    host -- exec --> box
    box -- "설치 단계<br/>(실행 단계는 기본 차단)" --> proxy
    proxy -- 허용 도메인만 --> reg
    box -. "기록된 출력 / 웹 페이지" .-> cap
    cap -- "tar로 꺼내 파일별 검사" --> out
```

1. 샌드박스를 외부로 나가는 길이 없는 내부 네트워크에 띄우고, 저장소를 계획의 커밋으로 고정해 받습니다.
2. `install` 단계는 허용 목록 프록시를 거쳐 실행합니다.
3. 프록시를 떼고 `run` 단계를 가상 터미널에서 실행합니다. 실행 중 외부 API가 필요하면 그 도메인만 열 수 있습니다.
4. 캡처 컨테이너가 터미널 출력과 Claude 세션은 네트워크 없이 그립니다. 웹 앱은 샌드박스 내부 네트워크에만 붙어 페이지를 열고, 계획대로 클릭·입력한 뒤 스크린샷을 찍습니다.
5. 판정을 계산하고 모든 자원을 지운 뒤, 요약 페이지를 엽니다.

**네트워크 모드**

| | `none` | `allowlist` | `open` |
| --- | --- | --- | --- |
| 설치 단계 | — | **기본값** · 프로필 도메인 | 전체 허용 · `--allow-open` |
| 실행 단계 | **기본값** · 차단 | 지정 도메인만 · `--allow-run-hosts` | 전체 허용 · `--allow-open` |

위협 모델과 실측 결과는 [보안 모델](docs/ko/security.md)에 있습니다.

## 🛠 명령

| 명령 | 하는 일 |
| --- | --- |
| `sbx detect` | 설치된 런타임, 버전, 루트리스 여부 |
| `sbx validate plan.json` | 계획 검사, 위험 항목 경고 |
| `sbx run plan.json --open` | 생성 → 받기 → 설치 → 차단 → 시연 → 캡처 → 리포트 → 삭제 → 요약 페이지 열기 |
| `sbx report <결과 폴더> --open` | 로그로 리포트를 다시 만들어 열기 |
| `sbx gc [--images]` | 남은 `sbx` 컨테이너·볼륨·네트워크 정리 (이전 버전 이미지도) |

<details>
<summary><b><code>sbx run</code> 옵션 전체</b></summary>

| 옵션 | 뜻 |
| --- | --- |
| `--backend podman\|nerdctl\|docker` | 런타임 지정 (기본: 계획 값, 없으면 자동. 루트리스 우선) |
| `--runtime runsc\|kata` | gVisor·Kata로 격리 강화 (해당 런타임 필요) |
| `--out <폴더>` | 결과 상위 폴더 (기본 `~/sandbox-eval-results`) |
| `--open` | 끝나면 `report.html` 열기 (macOS `open`, Linux `xdg-open`) |
| `--note "<내용>"` | 이번 시도에서 계획을 고친 내용. 리포트에 기록 |
| `--env-file <파일>` | 실제 API 키 주입 (`KEY=VALUE`) |
| `--allow-open` | 설치 또는 실행 단계 전체 외부망 허용 |
| `--allow-run-hosts` | 실행 단계 지정 도메인 허용 |
| `--allow-extra-hosts` | 설치 단계 프로필 밖 도메인 허용 |
| `--allow-pipe-install` | `curl … \| sh` 형태 설치 허용 |
| `--allow-secrets` | `--env-file` 사용 허용 |

종료 코드: `verified` 0 · `partial`/`failed` 1 · `unverified` 3 · 실행기 오류·승인 누락 2

</details>

## 📚 문서

| | 문서 | 내용 |
| --- | --- | --- |
| 🧭 | [사용 가이드](docs/ko/usage.md) | 설치, 스킬 연결, 결과 받기, 직접 실행, 재시도, API 키, Claude 스킬 평가 |
| 💬 | [스킬 사용 예시](docs/ko/skill-examples.md) | Claude와의 실제 대화 4가지와 요청 문구 요령 |
| 📝 | [계획 파일 작성](docs/ko/plan.md) | `plan.json` 전체 필드, 네트워크 모드, Node·Python 예시 |
| 📦 | [결과물과 판정](docs/ko/output.md) | 결과 폴더, `report.html`, `report.json`, 판정 규칙 |
| 🔒 | [보안 모델](docs/ko/security.md) | 위협과 통제, 네트워크 단계, 실측 결과, 한계 |
| 🩺 | [문제 해결](docs/ko/troubleshooting.md) | 단계별 증상 → 원인 → 해결 |
| 🧑‍💻 | [개발 가이드](docs/ko/development.md) | 코드 구조, 시험, 이미지·프로필·런타임 추가 |
| 🗂 | [평가 예시](examples/README.md) | 실제 평가 결과 폴더 |
| 🗺 | [로드맵](ROADMAP.md) | 앞으로 할 일 |
| 📐 | [상세 설계](docs/design/detailed-design.md) · [구현 설계](docs/design/implementation-design.md) | 설계 배경과 결정 기록 |

## 🤝 기여

버그 제보, 다른 런타임에서의 평가 결과, 새 기본 이미지나 네트워크 프로필을 환영합니다. [`good first issue`](https://github.com/spro1/sandbox-eval/labels/good%20first%20issue)나 [`help wanted`](https://github.com/spro1/sandbox-eval/labels/help%20wanted)부터 시작하거나 [Discussions](https://github.com/spro1/sandbox-eval/discussions)에서 물어보세요. [CONTRIBUTING.md](CONTRIBUTING.md)와 [행동 강령](CODE_OF_CONDUCT.md)을 참고하세요. 샌드박스 탈출 같은 보안 문제는 공개 이슈 대신 [SECURITY.md](SECURITY.md)의 방법으로 알려 주세요.

<details>
<summary><b>저장소 구조와 시험</b></summary>

```
scripts/sbx            실행기 진입점 (호스트에서 실행하는 유일한 명령)
scripts/sbxlib/        런타임 드라이버 · 계획 검사 · 실행 · 판정과 리포트
images/                샌드박스 기본 이미지 · 허용 목록 프록시 · 캡처 이미지
profiles/              네트워크 허용 목록 (npm, pypi, github)
tests/                 단위 시험 · 종단·격리 시험 계획
examples/              실제 평가 결과 폴더
docs/                  영문 문서 · index.html 소개 페이지 · ko/ 한국어 번역 · assets/ 이미지 · design/ 설계 기록
SKILL.md               Claude 스킬 절차와 금지 사항
```

```sh
python3 -m unittest discover tests                                  # 단위 시험 (런타임 불필요)
scripts/sbx run tests/e2e_cowsay.json                               # Node 종단 → verified
scripts/sbx run tests/e2e_python.json                               # Python 종단 → verified
scripts/sbx run tests/e2e_isolation.json                            # 격리 → 시연 4단계 모두 차단, failed
scripts/sbx run tests/e2e_run_allowlist.json --allow-run-hosts      # 실행 단계 허용 목록 → verified
scripts/sbx run tests/e2e_web.json                                  # 웹 UI: Express 앱에 로그인 → verified
scripts/sbx run tests/e2e_open_mode.json --allow-open                # open 모드: 공개 호스트만 → verified
scripts/sbx run tests/e2e_disk_limit.json                           # /work 한도: 두 쓰기 모두 중단 → partial
```

</details>

---

<sub>검증 환경: macOS arm64 · Podman 6.0.1 루트리스 · Claude Code 2.1. 라이선스: [Apache-2.0](LICENSE).</sub>
