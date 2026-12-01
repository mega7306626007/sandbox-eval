# 📦 결과물과 판정

<sub>[← README](../../README.ko.md) · [English](../output.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · **결과물** · [보안](security.md) · [문제 해결](troubleshooting.md) · [개발](development.md)</sub>

> [!NOTE]
> 영문 문서가 기준이고 이 문서는 번역본입니다. 실행기 출력과 생성 파일(`report.html`, `usage.md`)은 영어로 나옵니다.

평가 한 번은 `~/sandbox-eval-results/<저장소 이름>@<커밋 7자리>/` 폴더 하나를 남깁니다. 어느 폴더에서 실행해도 결과는 이곳에 모입니다(`--out`으로 바꿀 수 있음). 이 폴더만 있으면 다른 입력 없이 사용법 문서나 카드뉴스를 만들 수 있습니다.

## 폴더 구성

```
~/sandbox-eval-results/cowsay@eef317a/
  report.html          요약 페이지 (브라우저로 열기)
  logs/browser.json    브라우저 단계의 페이지별 결과 (status, error, page_contains)
  plan.json            실행한 계획 (마지막 시도)
  report.json          판정과 단계별 결과
  usage.md             사람이 읽는 사용법
  shots/
    01-hello.raw.png   시연 단계 스크린샷 (번호는 캡처한 순서)
    02-dragon.raw.png
  logs/
    steps.jsonl        모든 시도의 단계별 기록
    run.json           실행 환경, 시도 번호, 오류, 정리 결과
    proxy.log          설치 단계 프록시 접속 기록
```

같은 저장소·커밋을 다시 실행하면 같은 폴더에 이어서 기록합니다. `steps.jsonl`과 `proxy.log`는 쌓이고, 나머지는 마지막 시도로 덮어씁니다.

## 판정

| 판정 | 조건 | 종료 코드 | 카드뉴스 표현 |
| --- | --- | --- | --- |
| `verified` | 받기·설치 단계가 모두 통과하고, 시연 단계도 모두 통과 | 0 | "직접 실행해 확인" |
| `partial` | 설치는 통과, 시연 일부만 통과 | 1 | 통과한 기능에 한해 "직접 확인" |
| `failed` | 받기·설치 단계 중 하나라도 실패, 또는 시연 단계가 하나도 통과하지 못함 | 1 | 소개하지 않거나 "설치 실패" 사실만 |
| `unverified` | `requires` 때문에 실행하지 않음 | 3 | "공식 문서 기준"으로만 |

- 판정은 `expect` 결과로만 계산합니다. 사람이나 에이전트의 인상은 들어가지 않습니다.
- 기록이 없는 단계(중단, 제한 시간 초과)는 `skipped`로 셉니다. 중간에 멈춘 평가가 `verified`로 나오는 일은 없습니다.
- 실행기 오류나 Ctrl-C로 끝나면 종료 코드는 2이고, 판정은 그때까지의 기록으로 계산됩니다.
- 캡처가 실패해도 판정은 바뀌지 않습니다. `capture_error`에 이유가 남습니다.

## `report.json`

```json
{
  "schema": "sandbox-eval/report/v1",
  "source": { "repo": "https://github.com/piuccio/cowsay", "commit": "eef317a…", "license": "MIT" },
  "environment": {
    "backend": "podman", "version": "6.0.1", "runtime": "default", "rootless": true,
    "arch": "arm64", "memory_mb": 1944, "image_digest": "35fdcddb…"
  },
  "verdict": "verified",
  "summary": "설치 통과, 시연 2단계 중 2단계 통과",
  "steps": [
    { "id": "_fetch", "phase": "install", "status": "pass", "exit": 0, "seconds": 0.9 },
    { "id": "install", "phase": "install", "status": "pass", "exit": 0, "seconds": 2.4 },
    { "id": "hello", "phase": "run", "status": "pass", "exit": 0, "seconds": 0.2,
      "caption": "기본 사용: 소가 말하게 하기", "shots": ["shots/01-hello.raw.png"] }
  ],
  "unverified": [],
  "network": { "install": "allowlist:npm,github", "run": "none" },
  "attempts": 2,
  "plan_changes": [ { "attempt": 2, "note": "prepare 스크립트가 rollup을 요구해 개발 의존성 설치를 먼저 실행" } ],
  "rejected_files": [],
  "capture_error": null,
  "error": null,
  "interrupted": false,
  "cleanup": { "leftovers": [] }
}
```

| 필드 | 설명 |
| --- | --- |
| `environment.image_digest` | 샌드박스 기본 이미지 ID. 같은 이미지로 재현했는지 확인할 때 씀 |
| `environment.memory_mb` | 실제로 적용한 메모리 한도 |
| `network.install` / `network.run` | `none`, `open`, `allowlist:<프로필·도메인>` |
| `steps[].id = "_fetch"` | 실행기가 넣는 저장소 받기 단계. 계획에는 없음 |
| `steps[].status` | `pass` `fail` `timeout` `skipped` |
| `steps[].reasons` | 실패 이유 (`종료 코드 1 (기대 0)`, `출력에 'Usage' 없음` 등) |
| `unverified` | 실행하지 않은 이유 목록 |
| `attempts` | 이 폴더에서 실행한 횟수 |
| `plan_changes` | `--note`로 남긴 계획 수정 기록 |
| `rejected_files` | 캡처 컨테이너에서 꺼내다 거부한 파일과 이유 |
| `error` | 실행기 오류 (이미지 빌드 실패, 런타임 오류 등) |
| `cleanup.leftovers` | 지우지 못한 자원. 비어 있지 않으면 `sbx gc` |

## `report.html`

결과를 사람이 확인하는 첫 화면입니다. `sbx run --open`이면 실행이 끝나고 기본 브라우저로 열립니다. 스킬로 평가하면 항상 열립니다.

- 판정 배지와 요약, 실행하지 못한 이유·오류·정리되지 않은 자원
- 단계 표: 단계, 명령, 결과(실패 이유 포함), 소요 시간
- 스크린샷 전부와 설명
- 실패한 단계의 명령과 출력 마지막 15줄
- 실행 환경, 네트워크 모드, 시도 횟수와 계획 수정 기록, `usage.md`·`report.json` 링크

밝은·어두운 테마를 시스템 설정에 따라 고릅니다. 외부 파일을 불러오지 않으므로 폴더째 옮겨도 그대로 열립니다.

페이지에 들어가는 출력은 평가 대상 도구가 만든 글이라 신뢰할 수 없습니다. 그래서 모든 글을 이스케이프하고, 스크립트는 넣지 않으며, 보안 정책(`default-src 'none'`)으로 스크립트와 외부 요청을 막습니다.

## `usage.md`

- 머리말: 저장소, 커밋, 판정, 실행 환경, 네트워크 모드
- 통과한 단계마다 절 하나: `caption`(없으면 `id`)을 제목으로, 명령과 출력 앞 20줄, 첫 스크린샷
- **확인하지 못한 것**: 실패하거나 건너뛴 단계의 명령, 이유, 오류 마지막 5줄

통과하지 않은 명령은 사용법 본문에 싣지 않습니다. 출력은 색상 코드를 지운 텍스트입니다.

## 스크린샷

| 항목 | 값 |
| --- | --- |
| 파일 이름 | `NN-<단계 id>.raw.png` |
| 크기 | 1600×1000, 2배 밀도 (실제 3200×2000 픽셀) |
| 터미널 | 100열, 최대 30행, DejaVu Sans Mono + Noto Sans Mono CJK |
| 프롬프트 | `sbx@sandbox:~$ <명령>` 고정. 내 사용자 이름·경로가 찍히지 않음 |
| 긴 출력 | 앞뒤만 남기고 가운데에 `… N줄 생략 …` 표시 |
| 실패한 단계 | 마지막 줄에 빨간색 `✗ exit N`. 오류 화면도 판정의 증거로 남김 |

출력은 실제 실행 때 가상 터미널에서 기록한 것을 그대로 다시 그립니다. 색상 코드도 보존됩니다.


## 스크린샷 종류

| 단계 capture | 파일 이름 | 내용 |
| --- | --- | --- |
| `terminal` | `NN-<id>.raw.png` | 터미널 출력. 길면 화면 행 단위로 접음 |
| `claude` | `NN-<id>.raw.png` | Claude 세션: 불러온 스킬, 도구 호출, 응답, 결과 |
| `browser` | `NN-<id>.pK.raw.png` | 단계의 K번째 페이지, 동작을 마친 뒤 |

## `logs/steps.jsonl`

한 줄이 한 단계 실행 하나입니다.

```json
{"id": "hello", "phase": "run", "cmd": "cowsay hello", "exit": 0, "seconds": 0.2,
 "stdout": " _______\r\n< hello >\r\n…", "stderr": "", "expect": {"exit": 0, "stdout_contains": "hello"},
 "status": "pass", "reasons": [], "attempt": 2}
```

`sbx report <결과 폴더>`는 이 파일과 `run.json`으로 `report.json`·`usage.md`·`report.html`을 다시 만듭니다. 판정 규칙을 바꾼 뒤 기존 결과를 다시 계산할 때 씁니다.

## 결과물을 공유하기 전에

> [!WARNING]
> - 결과 폴더의 내용은 평가 대상 도구가 출력한 것입니다. 도구가 키나 내부 주소를 출력했다면 로그·`usage.md`·스크린샷에 그대로 남습니다.
> - `usage.md`와 로그는 신뢰할 수 없는 출력을 담고 있습니다. 다른 에이전트에게 넘길 때도 지시가 아닌 데이터로 다루게 하세요.

---

<sub>[← README](../../README.ko.md) · [English](../output.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · **결과물** · [보안](security.md) · [문제 해결](troubleshooting.md) · [개발](development.md)</sub>
