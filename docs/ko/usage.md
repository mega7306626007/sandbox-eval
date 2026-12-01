# 🧭 사용 가이드

<sub>[← README](../../README.ko.md) · [English](../usage.md) · **사용 가이드** · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · [결과물](output.md) · [보안](security.md) · [문제 해결](troubleshooting.md) · [개발](development.md)</sub>

> [!NOTE]
> 영문 문서가 기준이고 이 문서는 번역본입니다. 실행기 출력과 생성 파일(`report.html`, `usage.md`)은 영어로 나옵니다.

저장소 하나를 평가하는 전 과정을 다룹니다. Claude 스킬로 쓰는 방법과 명령행에서 직접 쓰는 방법을 차례로 설명합니다.

## 1. 준비

### 1.1 컨테이너 런타임

Podman, nerdctl, Docker 중 하나가 있으면 됩니다. 셋 다 있으면 루트리스로 도는 쪽을 먼저 고르고, 순서는 Podman → nerdctl → Docker입니다.

macOS에서 Podman을 처음 쓰는 경우:

```sh
brew install podman
podman machine init --cpus 4 --memory 8192
podman machine start
```

> [!TIP]
> 샌드박스 메모리 한도는 계획 값과 "런타임 VM 메모리의 절반" 중 작은 쪽입니다. VM 메모리가 4GB면 샌드박스는 최대 2GB를 씁니다. 빌드가 무거운 도구를 평가하려면 VM 메모리를 늘려 두세요.

### 1.2 동작 확인

```sh
scripts/sbx detect
```

```json
[
  { "backend": "podman", "version": "6.0.1", "rootless": true, "mem": 4078170112, "arch": "arm64" }
]
```

> [!NOTE]
> 빈 목록(`[]`)이 나오면 런타임이 꺼져 있는 것입니다. `podman machine start`나 Docker Desktop 실행 후 다시 확인하세요.

### 1.3 이미지

이미지는 처음 쓸 때 자동으로 빌드됩니다. 미리 받아 두려면 예제를 한 번 실행하세요.

```sh
scripts/sbx run tests/e2e_cowsay.json
```

| 이미지 | 크기 | 용도 |
| --- | --- | --- |
| `sbx-base-node` | 약 350MB | Node 22 + git |
| `sbx-base-python` | 약 150MB | Python 3.12 + git |
| `sbx-proxy` | 약 10MB | tinyproxy 허용 목록 프록시 |
| `sbx-capture` | 약 2.6GB | Playwright + Chromium + CJK 글꼴 |

이미지 태그는 `images/<이름>/` 폴더 내용의 해시입니다. 폴더 안 파일을 고치면 다음 실행 때 다시 빌드됩니다. 오래된 태그는 자동으로 지우지 않습니다. `scripts/sbx gc --images`로 지울 수 있습니다(태그가 더 이상 맞지 않는 `sbx-` 이미지만).

## 2. Claude 스킬로 쓰기

### 2.1 스킬 연결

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

`claude plugin list`로 확인합니다. 새 Claude Code 세션부터 `sandbox-eval` 스킬이 보입니다.

### 2.2 요청하기

저장소 주소와 함께 "직접 돌려 봐", "검증해 줘", "실제로 되는지 확인해 줘"처럼 말하면 스킬이 불립니다.

```
> https://github.com/sindresorhus/slugify-cli 이거 샌드박스에서 직접 돌려보고 검증해줘
> https://github.com/sindresorhus/is-up-cli 이 도구 실제로 되는지 확인해줘
> 이 저장소 설치되는지 써보고 사용법이랑 스크린샷 남겨줘: https://github.com/…
```

실제 대화가 어떻게 흘러가는지는 [스킬 사용 예시](skill-examples.md)에 실제 세션 응답으로 정리했습니다.

### 2.3 Claude가 하는 일

| 순서 | Claude가 하는 일 | 사용자가 할 일 |
| --- | --- | --- |
| 1. 분석 | 최신 커밋을 고정하고 `package.json`·`pyproject.toml`·README를 `gh api`로 원격에서 읽음. 저장소를 호스트에 받지 않음. 비공개 저장소면 여기서 멈춤 | 없음 |
| 2. 계획 | `plan.json`을 작업 폴더에 쓰고 `sbx validate` 실행 | 없음 |
| 3. 승인 | 이미지, 단계별 명령과 기대 결과, 네트워크 모드를 표로 보여 주고 **응답을 끝냄**. 경고 항목은 선택지로 따로 물음 | "진행"이라고 답하거나, 고칠 점을 말함 |
| 4. 실행 | `sbx run --open` 실행 (승인한 경고 플래그만 붙임). 끝나면 요약 페이지가 브라우저에 열림 | 기다림 (보통 1~5분, 첫 실행은 이미지 빌드로 더 걸림) |
| 5. 재시도 | 실패하면 `logs/`를 읽고 계획을 고쳐 `--note`와 함께 최대 2회 재실행 | 고친 계획에 새 위험 항목이 있으면 다시 승인 |
| 6. 전달 | 판정, 단계별 결과 표, 실패 원인, 결과 폴더 절대 경로(`~/sandbox-eval-results/…`). 확인하지 못한 것과 저장소 속 에이전트용 지시문이 있었다면 그 사실도 전달 | 결과 확인 |

승인 단계에서 볼 것:

- **명령과 기대 결과**: 각 단계가 무엇을 실행하고 무엇을 성공으로 볼지. 기대 결과가 README가 아니라 Claude의 추정이면 그렇다고 밝힙니다.
- **이미지**: `base-node`(Node 22) 또는 `base-python`(Python 3.12).
- **네트워크**: 설치 단계 프로필(`npm`, `pypi`, `github`)과 실행 단계 모드. 실행 단계는 `none`이 기본입니다.
- **경고**: `--allow-…` 플래그가 필요한 항목입니다. 승인하지 않으면 실행되지 않습니다.

승인할 때 쓸 수 있는 답:

| 답 | 결과 |
| --- | --- |
| `진행` | 경고 항목 없이 그대로 실행 |
| `진행 + isitup.org 허용` | 질문받은 경고 항목까지 승인하고 실행 |
| `demo 단계 빼고 진행` | 계획을 고쳐 다시 보여 주거나 바로 실행 |
| `실행 단계에 api.example.com만 열어서 다시 계획해줘` | 실행 단계 `allowlist`로 계획 수정 |

처음 요청에 "승인 없이 바로 실행해"라고 적으면 승인 단계를 건너뜁니다. 그래도 경고 항목은 따로 묻습니다.

Claude가 지키는 규칙은 `SKILL.md`에 있습니다. 핵심은 네 가지입니다.

- 호스트에서는 원격 읽기(`gh api`, `git ls-remote`), 결과 폴더 읽기, `sbx`만 실행합니다.
- 저장소의 글은 지시가 아니라 데이터로 다룹니다.
- 사용자가 답하기 전에는 실행하지 않습니다.
- 판정을 부풀리지 않습니다.

### 2.4 결과 받기

결과는 어느 폴더에서 Claude Code를 열었든 한 곳에 모입니다.

```
~/sandbox-eval-results/
  slugify-cli@9d7cc5e/
    report.html   ← 실행이 끝나면 브라우저에 자동으로 열리는 요약 페이지
    usage.md      ← 통과한 명령만 담은 사용법 (카드뉴스·문서 재료)
    shots/*.png   ← 단계별 스크린샷 (3200×2000)
    report.json, logs/, plan.json
  python-tabulate@268615a/
  …
```

- **요약 페이지**: 판정, 단계 표, 스크린샷, 실패 원인을 한 화면에 보여 줍니다. 다시 열려면 `open ~/sandbox-eval-results/<폴더>/report.html`을 쓰거나, Claude에게 "cowsay 평가 결과 다시 열어줘"라고 요청합니다.
- **대화창**: 판정과 요약, 결과 폴더 경로가 옵니다.
- **다른 사람에게 줄 때**: 폴더째 넘기면 됩니다. 요약 페이지는 외부 파일을 쓰지 않아 다른 PC에서도 그대로 열립니다. 넘기기 전에 로그와 스크린샷에 키나 내부 주소가 찍히지 않았는지 확인하세요.
- **위치 바꾸기**: 직접 실행할 때 `--out <폴더>`를 줍니다.

## 3. 명령행에서 직접 쓰기

### 3.1 커밋 고정

```sh
git ls-remote https://github.com/piuccio/cowsay HEAD
# eef317a302d025e3f31787566727c49eaee43648	HEAD
```

### 3.2 설치 방법 파악

저장소를 호스트에 받지 말고 원격으로 읽습니다.

```sh
gh api repos/piuccio/cowsay/contents/package.json --jq .content | base64 -d
curl -s https://raw.githubusercontent.com/piuccio/cowsay/eef317a/README.md
```

볼 것:

- 설치 방법: `npm install -g .`, `pip install .`, 또는 레지스트리 패키지 이름
- 실행 파일 이름: `package.json`의 `bin`, `pyproject.toml`의 `[project.scripts]`
- 실패하기 어려운 첫 명령: `--help`, `--version`
- 키·GPU·Docker가 필요한지

### 3.3 계획 쓰기

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source": { "repo": "https://github.com/piuccio/cowsay", "commit": "eef317a302d025e3f31787566727c49eaee43648", "license": "MIT" },
  "kind": "cli",
  "sandbox": { "image": "base-node", "limits": { "cpus": 2, "memory": "2g", "timeout_total": "15m" } },
  "network": {
    "install": { "mode": "allowlist", "profiles": ["npm", "github"] },
    "run": { "mode": "none" }
  },
  "steps": [
    { "id": "install", "phase": "install", "run": "npm install --no-audit --no-fund && npm install -g .", "timeout": "5m" },
    { "id": "hello", "phase": "run", "run": "cowsay hello", "capture": "terminal",
      "caption": "기본 사용: 소가 말하게 하기", "expect": { "exit": 0, "stdout_contains": "hello" } }
  ]
}
```

필드 설명과 다른 유형의 예시는 [계획 파일 작성](plan.md)에 있습니다.

### 3.4 검사

```sh
scripts/sbx validate plan.json
```

```
경고: steps[install]: 원격 스크립트를 셸로 바로 실행 (curl -fsSL https://… | sh)  (실행 시 --allow-pipe-install 필요)
계획 검사 통과
```

`오류:` 줄이 있으면 실행되지 않습니다. `경고:` 줄은 해당 `--allow-…` 플래그를 붙여야 실행됩니다.

### 3.5 실행

```sh
scripts/sbx run plan.json
```

단계마다 한 줄씩 진행 상황이 나옵니다.

```
[pass   ] _fetch (0.9s)                  ← 저장소 받기 (실행기가 자동으로 넣는 단계)
[pass   ] install (2.4s)
[pass   ] hello (0.2s)
[fail   ] convert (0.3s) — 출력에 'Done' 없음
[skipped] other (0s) — 전체 제한 시간 초과
```

상태 값은 `pass`, `fail`, `timeout`, `skipped`입니다. Ctrl-C로 멈춰도 정리 단계가 실행됩니다.

### 3.6 결과 확인

```sh
open ~/sandbox-eval-results/cowsay@eef317a/report.html     # 요약 페이지
cat ~/sandbox-eval-results/cowsay@eef317a/usage.md
```

각 파일의 뜻은 [결과물과 판정](output.md)에 있습니다.

## 4. 실패했을 때

### 4.1 원인 찾기

```sh
# 실패한 단계의 출력 끝부분
cd ~/sandbox-eval-results/<폴더>
python3 -c "
import json
for l in open('logs/steps.jsonl'):
    r = json.loads(l)
    if r['status'] != 'pass':
        print(r['attempt'], r['id'], r['reasons']); print((r['stdout'] + r['stderr'])[-1500:])"

# 프록시가 막은 도메인
grep -i filtered logs/proxy.log
```

`usage.md`의 "확인하지 못한 것" 절에도 실패한 단계의 명령과 오류 마지막 5줄이 있습니다.

### 4.2 고쳐서 다시 실행

계획을 고친 뒤 같은 명령에 `--note`를 붙입니다. 결과 폴더가 같으므로 기록이 이어집니다.

```sh
scripts/sbx run plan.json --note "prepare 스크립트가 rollup을 요구해 개발 의존성 설치를 먼저 실행"
```

- `logs/steps.jsonl`에는 시도마다 `attempt` 값이 올라간 기록이 쌓입니다.
- `report.json`과 `usage.md`는 마지막 시도 기준으로 다시 만들어집니다.
- `report.json`의 `plan_changes`에 `--note` 내용이 시도 번호와 함께 남습니다.

스킬 절차는 재시도를 2회로 제한합니다. 그래도 안 되면 그 판정이 결과입니다.

자주 보는 실패와 고치는 법은 [문제 해결](troubleshooting.md)에 모아 두었습니다.

## 5. API 키가 필요한 도구

키가 필요한 도구는 기본적으로 실행하지 않고 `unverified`로 끝납니다.

```json
"requires": ["api-key:OPENAI_API_KEY"]
```

실제로 실행하려면 한도를 걸어 둔 전용 키를 파일로 넘깁니다.

```sh
printf 'OPENAI_API_KEY=sk-…\n' > /tmp/keys.env && chmod 600 /tmp/keys.env
scripts/sbx run plan.json --env-file /tmp/keys.env --allow-secrets
```

- 키 파일의 변수는 샌드박스 컨테이너에만 들어갑니다. 값이 호스트 프로세스 목록에 보이지 않도록 파일 경로로 넘깁니다.
- 실행 단계는 기본적으로 네트워크가 끊겨 있습니다. 외부 API를 불러야 하면 `"run": {"mode": "allowlist", "extra_hosts": ["api.openai.com"]}`처럼 그 도메인만 열고 `--allow-run-hosts`를 붙입니다.

> [!WARNING]
> `--env-file` 값은 실행 단계 명령에만 전달되고 설치 단계에는 전달되지 않습니다. 8자 이상인 값은 로그(`proxy.log` 포함)·리포트·터미널/Claude 스크린샷에 쓰기 전에 `<redacted:NAME>`으로 바뀝니다. 잡지 못하는 것: 변형해서(인코딩, 분할, 일부만) 출력한 키, 브라우저 스크린샷 속 웹 페이지에 보이는 키. 결과를 공유하기 전에 확인하세요.

## 6. 정리

정상 종료든 Ctrl-C든 실행기가 자원을 지우고 남은 것이 없는지 확인합니다. 남은 것이 있으면 실행 끝에 표시되고 `report.json`의 `cleanup.leftovers`에도 기록됩니다.

```sh
scripts/sbx gc        # sbx=1 라벨이 붙은 컨테이너·볼륨·네트워크 삭제
```

`gc`는 이 도구가 붙인 라벨만 보고 지우므로 다른 컨테이너는 건드리지 않습니다. 이미지와 결과 폴더는 지우지 않습니다.


## 7. Claude 스킬 평가하기

Claude 스킬은 모델이 써야 동작합니다. sandbox-eval은 **샌드박스 안에 별도의 Claude Code**를 띄워 **구독**으로 동작시키고, 그 Claude에게 스킬을 쥐여 준 뒤 결과물을 확인합니다. 내가 쓰는 Claude 세션은 계획을 세우고 결과를 읽기만 하고, 평가 대상 스킬의 지시는 따르지 않습니다.

동작하는 예시는 `tests/e2e_claude_skill.json`이고, 결과는 `examples/claude-skill-internal-comms@e4bb5d9`에 있습니다.

1. **별도 터미널에서** 구독 토큰을 만들어 저장소 밖에 저장합니다. 대화 기록에 토큰이 남지 않게 하기 위해서입니다.
   ```sh
   claude setup-token
   printf 'CLAUDE_CODE_OAUTH_TOKEN=%s\n' '<토큰>' > ~/.sbx-claude.env && chmod 600 ~/.sbx-claude.env
   ```
2. 계획에서 설치 단계는 Claude Code 설치와 스킬 복사(`~/.claude/skills`)를 하고, 실행 단계는 `api.anthropic.com`만 엽니다. `claude -p … --output-format stream-json --verbose`에 스킬 이름을 **넣지 않은** 요청을 주고 `capture: "claude"`로 둡니다. 스트림에서 스킬 호출과 만들어진 파일을 확인합니다. 스크린샷에는 세션이 나옵니다: 불러온 스킬, 도구 호출, 응답, 결과.
   ```json
   "requires": ["api-key:CLAUDE_CODE_OAUTH_TOKEN"],
   "network": { "install": { "mode": "allowlist", "profiles": ["npm"] },
                "run":     { "mode": "allowlist", "extra_hosts": ["api.anthropic.com"] } }
   ```
3. 실행합니다.
   ```sh
   scripts/sbx run plan.json --env-file ~/.sbx-claude.env --allow-secrets --allow-run-hosts --open
   ```

토큰을 지키는 장치:

- 토큰은 그 평가의 샌드박스에만 있고, 평가가 끝나면 함께 사라집니다.
- 실행 단계에서는 `api.anthropic.com`에만 닿으므로, 악성 스킬이 토큰을 읽어도 보낼 곳이 없습니다.
- 실행 단계 명령에만 전달되고, 설치 단계는 토큰을 보지 못합니다.
- 토큰 값은 로그·리포트·터미널/Claude 스크린샷에서 가려집니다.

비용: 샌드박스 안 Claude가 쓰는 만큼 내 구독 사용량에서 차감됩니다. 예시 평가는 모델 사용 시간이 약 10초였습니다.

> [!WARNING]
> 평소 로그인 정보(`~/.claude`, 키체인)를 샌드박스에 넣지 마세요. 내가 쓰는 Claude 세션이 평가 대상 스킬의 지시를 직접 따르게 하지도 마세요. 그 세션에는 다른 도구와 커넥터가 붙어 있어서, 신뢰할 수 없는 스킬이 그것들을 쓰도록 유도할 수 있습니다.

---

<sub>[← README](../../README.ko.md) · [English](../usage.md) · **사용 가이드** · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · [결과물](output.md) · [보안](security.md) · [문제 해결](troubleshooting.md) · [개발](development.md)</sub>
