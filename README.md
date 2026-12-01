# sandbox-eval

GitHub 저장소 주소 하나를 받아 **내 PC의 격리된 컨테이너 안에서** 직접 설치·실행해 보고, 그 결과를 판정·사용법 문서·터미널 스크린샷으로 남기는 도구입니다. Claude 스킬로 쓰도록 만들었고, 명령행에서 직접 쓸 수도 있습니다.

```
$ scripts/sbx run plan.json
[pass   ] _fetch (0.9s)
[pass   ] install (2.4s)
[pass   ] hello (0.2s)
[pass   ] dragon (0.1s)

판정: verified
결과: /Users/<나>/sandbox-eval-results/cowsay@eef317a
요약: /Users/<나>/sandbox-eval-results/cowsay@eef317a/report.html
```

```
~/sandbox-eval-results/cowsay@eef317a/
  report.html        요약 페이지: 판정, 단계 표, 스크린샷, 실패 원인 (--open이면 자동으로 열림)
  report.json        판정과 단계별 결과 (기계가 읽는 본체)
  usage.md           실제로 통과한 명령만 담은 사용법
  shots/01-hello.raw.png, 02-dragon.raw.png
  plan.json          실행한 계획
  logs/steps.jsonl   단계별 명령·출력·종료 코드
  logs/proxy.log     설치 단계에서 허용·차단된 접속
```

## 무엇을 보장하나

- **직접 돌려 본 것만 "검증됨"입니다.** 판정은 계획에 적은 기대 결과(`expect`)로만 계산합니다. `usage.md`에는 실제로 통과한 명령만 실립니다.
- **호스트에는 결과 폴더만 남습니다.** 평가 대상 저장소는 컨테이너 안에서만 받고 실행합니다. 끝나면 컨테이너·볼륨·네트워크를 지우고, 남은 것이 없는지 다시 확인합니다.
- **악성 저장소여도 호스트가 안전하도록 가둡니다.** 비루트 사용자, 모든 권한(capability) 제거, 읽기 전용 루트, 자원 제한을 겁니다. 설치 단계는 허용한 도메인으로만 나가고, 실행 단계는 기본적으로 네트워크가 끊깁니다. 실행 중 외부 API가 필요하면 그 도메인만 열 수 있고, 전체 허용은 따로 승인해야 합니다. 자세한 내용은 [보안 모델](docs/security.md)에 있습니다.

악성 여부를 판정하는 보안 진단 도구는 아닙니다. 성능 벤치마크도 하지 않습니다.

## 요구 사항

| 항목 | 조건 |
| --- | --- |
| Python | 3.10 이상 (표준 라이브러리만 사용, `pip install` 불필요) |
| 컨테이너 런타임 | Podman, nerdctl, Docker 중 하나. 자동으로 골라 씀 (루트리스 우선) |
| 디스크 | 이미지 약 3GB (캡처 이미지 2.5GB 포함) |
| 운영체제 | macOS, Linux. macOS에서는 Podman machine·Docker Desktop의 VM 위에서 돕니다 |

검증된 환경은 macOS(arm64) + Podman 6.0.1 루트리스이고, Claude Code 2.1에서 스킬로 불러 실제 저장소를 평가해 봤습니다. Docker·nerdctl은 같은 명령을 쓰도록 구현했지만 아직 실측하지 않았습니다.

## 빠른 시작

```sh
# 1. 런타임 확인
scripts/sbx detect

# 2. 예제 계획 검사
scripts/sbx validate tests/e2e_cowsay.json

# 3. 실행 (처음에는 이미지 빌드로 몇 분 걸림). --open이면 끝나고 요약 페이지가 열림
scripts/sbx run tests/e2e_cowsay.json --open

# 4. 결과 보기
open ~/sandbox-eval-results/cowsay@eef317a/report.html
```

## 두 가지 사용법

**Claude 스킬로 쓰기 (권장).** 폴더를 스킬 위치에 연결해 두고 Claude에게 저장소 주소를 주면 됩니다. Claude가 저장소를 읽고 계획을 쓰고, 승인을 받은 뒤 실행하고, 결과를 정리해 줍니다.

```sh
ln -s "$PWD" ~/.claude/skills/sandbox-eval
```

```
> https://github.com/sindresorhus/slugify-cli 이거 샌드박스에서 직접 돌려보고 검증해줘
```

Claude는 계획(명령, 기대 결과, 네트워크)을 표로 보여 주고 멈춥니다. "진행"이라고 답하면 실행하고, 판정과 결과 폴더를 알려 줍니다. 실제 대화는 [스킬 사용 예시](docs/skill-examples.md)에 있습니다.

**직접 쓰기.** `plan.json`을 손으로 쓰고 `scripts/sbx run`을 실행합니다.

두 방법 모두 [사용 가이드](docs/usage.md)에 단계별로 정리했습니다.

## 명령

| 명령 | 하는 일 | 종료 코드 |
| --- | --- | --- |
| `sbx detect` | 설치된 런타임, 버전, 루트리스 여부 출력 | 런타임 없음 2 |
| `sbx validate plan.json` | 계획 검사, 위험 항목 경고 | 오류 2, 경고만 있으면 0 |
| `sbx run plan.json` | 생성 → 받기 → 설치 → 네트워크 차단 → 시연 → 캡처 → 리포트 → 삭제 | verified 0, partial·failed 1, unverified 3, 실행기 오류·승인 누락 2 |
| `sbx report <결과 폴더> [--open]` | 로그로 `report.json`·`usage.md`·`report.html` 다시 생성 | 판정별 |
| `sbx gc` | 남은 `sbx` 컨테이너·볼륨·네트워크 정리 | 0 |

`run`의 선택 항목:

| 옵션 | 뜻 |
| --- | --- |
| `--backend podman\|nerdctl\|docker` | 런타임 지정 (기본: 계획 값, 없으면 자동) |
| `--runtime runsc\|kata` | gVisor·Kata로 격리 강화 (해당 런타임이 설치돼 있어야 함) |
| `--out <폴더>` | 결과 상위 폴더 (기본 `~/sandbox-eval-results`) |
| `--open` | 끝나면 `report.html`을 기본 브라우저로 열기 (macOS `open`, Linux `xdg-open`) |
| `--note "<내용>"` | 이번 시도에서 계획을 고친 내용. 리포트에 기록 |
| `--env-file <파일>` | 실제 API 키 주입 (`KEY=VALUE`). `--allow-secrets` 필요 |
| `--allow-open` | 설치 또는 실행 단계의 모든 외부 HTTP(S) 허용 (`mode: open`) |
| `--allow-run-hosts` | 실행 단계에서 지정한 도메인만 허용 (`run.mode: allowlist`) |
| `--allow-pipe-install` | `curl … \| sh` 형태 설치 허용 |
| `--allow-extra-hosts` | 프로필 밖 도메인 허용 |
| `--allow-secrets` | `--env-file` 사용 허용 |

## 동작 방식

```
호스트                         격리 영역 (컨테이너 런타임)
──────                         ─────────────────────────────────────────
sbx run ──exec──▶  [샌드박스] ──────────────▶ [프록시] ──허용 도메인──▶ npm·PyPI·GitHub
                     │  비루트·읽기 전용·자원 제한   설치 단계: 프로필 도메인
                     │                              실행 단계: 기본은 프록시 없음
                     │                                (allowlist면 지정 도메인만)
                     ▼
                   기록된 출력 ──▶ [캡처] 네트워크 없음, xterm.js로 그려 PNG
                                        │
결과 폴더 ◀──────── tar로 꺼내 검사 ─────┘
```

1. 샌드박스 컨테이너를 외부로 나가는 길이 없는 내부 네트워크에 띄웁니다.
2. 허용 목록 프록시를 같은 네트워크에 띄우고, 저장소를 `/work/src`에 받아 계획의 커밋으로 고정합니다.
3. `install` 단계를 프록시를 거쳐 실행합니다.
4. 프록시를 지웁니다. 기본(`run.mode: none`)이면 이제 샌드박스는 어디에도 접속할 수 없습니다. `allowlist`면 지정 도메인만 허용하는 프록시를, `open`이면 필터 없는 프록시를 다시 붙입니다.
5. `run` 단계를 가상 터미널에서 실행하고 출력을 기록합니다.
6. 네트워크 없는 캡처 컨테이너에서 기록된 출력을 그려 스크린샷을 찍습니다.
7. 판정을 계산하고 모든 자원을 지웁니다.

## 문서

| 문서 | 내용 |
| --- | --- |
| [스킬 사용 예시](docs/skill-examples.md) | Claude와의 실제 대화: 계획 → 승인 → 결과, 위험 항목 질문, 비공개 저장소, 요청 문구 요령 |
| [평가 예시](examples/README.md) | 실제 평가한 결과 폴더 (Node verified 1건, Python verified 1건, failed 1건) |
| [사용 가이드](docs/usage.md) | 설치, 스킬 연결, 저장소 하나 평가하기 전 과정, 재시도 |
| [계획 파일 작성](docs/plan.md) | `plan.json`의 모든 필드, 유형별 예시, 작성 요령 |
| [결과물과 판정](docs/output.md) | 결과 폴더 구성, `report.json` 필드, 판정 규칙, 카드뉴스 표현 |
| [보안 모델](docs/security.md) | 위협과 통제, 네트워크 2단계, 실측 결과, 알려진 한계 |
| [문제 해결](docs/troubleshooting.md) | 자주 보는 실패와 고치는 법 |
| [개발 가이드](docs/development.md) | 코드 구조, 시험, 이미지·프로필·런타임 추가 |
| [상세 설계](docs/design/detailed-design.md) · [구현 설계](docs/design/implementation-design.md) | 설계 배경, 결정 사항, 실측 기록 |

## 저장소 구조

```
scripts/sbx            실행기 진입점 (호스트에서 실행하는 유일한 명령)
scripts/sbxlib/        런타임 드라이버, 계획 검사, 실행, 판정·리포트
images/                샌드박스 기본 이미지, 허용 목록 프록시, 캡처 이미지
profiles/              네트워크 허용 목록 (npm, pypi, github)
tests/                 단위 시험, 종단·격리 시험 계획
examples/              스킬로 실제 평가한 결과 폴더
docs/                  사용·계획·결과·보안·문제 해결·개발 문서, design/ 설계 기록
SKILL.md               Claude 스킬 절차와 금지 사항
```

## 시험

```sh
python3 -m unittest discover tests            # 단위 시험 (런타임 불필요)
scripts/sbx run tests/e2e_cowsay.json         # 종단 시험: verified 기대
scripts/sbx run tests/e2e_python.json         # Python 종단 시험: verified 기대
scripts/sbx run tests/e2e_isolation.json      # 격리 시험: 시연 4단계 모두 차단, failed 기대
scripts/sbx run tests/e2e_run_allowlist.json --allow-run-hosts   # 실행 단계 허용 목록: verified 기대
```

## 라이선스

미정. 공개 전에 정합니다.

## 현재 범위 (v0.1)

| 지원 | 아직 안 됨 |
| --- | --- |
| CLI 도구 평가 | 웹 UI 캡처 (v0.2) |
| 터미널 캡처 `raw` 프리셋 (1600×1000, 2배 밀도) | `card`·`reels` 프리셋 (v0.2) |
| Node 22, Python 3.12 기본 이미지 | Go·Rust 등 기본 이미지 |
| npm, PyPI, GitHub 네트워크 프로필 | crates, Go 모듈 프로필 |
| Podman (실측), nerdctl·Docker (미실측) | KVM 등 VM 드라이버 |
| | Docker·systemd·GPU가 필요한 도구 (`unverified` 처리) |
