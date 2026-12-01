# 📝 계획 파일 작성 (`plan.json`)

<sub>[← README](../../README.ko.md) · [English](../plan.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · **계획 작성** · [결과물](output.md) · [보안](security.md) · [문제 해결](troubleshooting.md) · [개발](development.md)</sub>

> [!NOTE]
> 영문 문서가 기준이고 이 문서는 번역본입니다. 실행기 출력과 생성 파일(`report.html`, `usage.md`)은 영어로 나옵니다.

실행기는 이 파일 하나만 읽습니다. Claude가 쓰고 사람이 승인 전에 읽고 고칠 수 있도록, 무엇을 어떤 네트워크에서 실행하고 무엇을 성공으로 볼지 모두 이 파일에 적습니다.

## 전체 구조

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source":   { "repo": "…", "commit": "…", "license": "…" },
  "kind": "cli",
  "requires": [],
  "sandbox":  { "backend": "auto", "runtime": "default", "image": "base-node",
                "limits": { "cpus": 2, "memory": "4g", "timeout_total": "20m" } },
  "network":  { "install": { "mode": "allowlist", "profiles": ["npm"], "extra_hosts": [] },
                "run": { "mode": "none" } },
  "steps":    [ … ],
  "capture":  { "presets": ["raw"], "theme": "dark" }
}
```

## 필드

### 최상위

| 필드 | 필수 | 값 | 설명 |
| --- | --- | --- | --- |
| `schema` | 예 | `sandbox-eval/plan/v1` | 형식 버전 |
| `source.repo` | 예 | `https://` 주소 | 평가할 저장소. 사용자 이름·포트가 들어간 주소는 거부 |
| `source.commit` | 예 | 소문자 16진수 7~40자리 | 받은 뒤 이 커밋으로 고정. 실제 HEAD가 다르면 받기 단계 실패. **40자리 전체를 권장**합니다 |
| `source.license` | 아니요 | 문자열 | 리포트에 그대로 기록 |
| `kind` | 아니요 | `cli` `web` `library` `skill` `mcp-server` | 기본 `cli`. v0.1은 모든 유형을 터미널 캡처로 처리 |
| `requires` | 아니요 | 목록 | 아래 표 참고 |

### `requires`

| 값 | 결과 |
| --- | --- |
| `docker`, `systemd`, `kernel-module`, `gpu` | 실행하지 않고 `unverified`. v0.1 컨테이너 범위 밖 |
| `api-key:<이름>` | `--env-file`에 그 이름이 없으면 `unverified`. 있으면 실행 (`--allow-secrets` 필요) |

`<이름>`은 대문자로 시작하는 대문자·숫자·밑줄입니다 (`api-key:OPENAI_API_KEY`).

### `sandbox`

| 필드 | 기본값 | 값 | 설명 |
| --- | --- | --- | --- |
| `backend` | `auto` | `auto` `podman` `nerdctl` `docker` | `--backend`가 우선 |
| `runtime` | `default` | `default` `runsc` `kata` | `--runtime`이 우선. gVisor·Kata가 설치돼 있어야 함 |
| `image` | 필수 | `base-node` `base-python` | `images/` 아래 `base-`로 시작하는 폴더 이름 |
| `limits.cpus` | `2` | 양수 | CPU 개수 |
| `limits.memory` | `4g` | `512m`, `4g` 형식 | 런타임 메모리의 절반을 넘으면 절반으로 낮춤 |
| `limits.timeout_total` | `20m` | `90s`, `20m`, `1h` | 전체 제한. 넘으면 남은 단계는 `skipped` |

기본 이미지:

| 이미지 | 들어 있는 것 | 전역 설치 위치 |
| --- | --- | --- |
| `base-node` | Node 22, npm, git (Debian bookworm) | `npm install -g` → `/work/.global/bin` |
| `base-python` | Python 3.12, pip, git (Debian bookworm) | `pip install` → `/work/.global/bin` (`PIP_USER=1`) |

`/work/.global/bin`은 `PATH`에 들어 있으므로 설치한 명령을 이름만으로 실행할 수 있습니다. `sudo`와 `apt-get install`은 쓸 수 없습니다 (비루트, 읽기 전용 루트).

### `network`

| 필드 | 기본값 | 값 | 설명 |
| --- | --- | --- | --- |
| `install.mode` | `allowlist` | `allowlist` `open` | `open`이면 필터 없는 프록시. `--allow-open` 필요 |
| `install.profiles` | `[]` | `npm` `pypi` `github` | `profiles/<이름>.txt`의 도메인을 허용 |
| `install.extra_hosts` | `[]` | 정확한 호스트 이름 | 프로필에 없는 도메인. 와일드카드 불가. `--allow-extra-hosts` 필요 |
| `run.mode` | `none` | `none` `allowlist` `open` | 아래 표 참고 |
| `run.profiles` | `[]` | 프로필 이름 | `run.mode: allowlist`일 때만 |
| `run.extra_hosts` | `[]` | 정확한 호스트 이름 | `run.mode: allowlist`일 때만. 와일드카드 불가 |

**단계별 네트워크 모드**

| 모드 | 설치 단계 | 실행 단계 | 승인 |
| --- | --- | --- | --- |
| `none` | 불가 | 기본값. 어디에도 접속 못 함 | 없음 |
| `allowlist` | 기본값. 프로필 + `extra_hosts` + 저장소 호스트 | 프로필 + `extra_hosts`만 (저장소 호스트는 자동 허용 안 함) | 설치: `extra_hosts`가 있으면 `--allow-extra-hosts` / 실행: `--allow-run-hosts` |
| `open` | 모든 공개 호스트 이름 (HTTP·443 포트). IP 직접 지정·`localhost`·내부 이름은 거부 | 같음 | `--allow-open` |

어떤 모드든 샌드박스는 외부망에 직접 붙지 않고 프록시를 거칩니다. 프록시를 지원하지 않는 프로그램은 `open`에서도 접속하지 못합니다.

실행 중 외부 API가 필요하면 `open`보다 `allowlist`를 먼저 씁니다.

```json
"run": { "mode": "allowlist", "extra_hosts": ["api.example.com"] }
```

저장소 호스트(`github.com` 등)는 자동으로 허용됩니다. 프로필별 도메인:

| 프로필 | 도메인 |
| --- | --- |
| `npm` | `registry.npmjs.org` |
| `pypi` | `pypi.org`, `files.pythonhosted.org` |
| `github` | `github.com`, `codeload.github.com`, `objects.githubusercontent.com`, `raw.githubusercontent.com`, `release-assets.githubusercontent.com` |

`github` 프로필은 설치 중에 다른 GitHub 저장소나 릴리스 파일을 받을 때 필요합니다 (git 의존성, 바이너리 내려받기 등).

### `steps[]`

| 필드 | 필수 | 값 | 설명 |
| --- | --- | --- | --- |
| `id` | 예 | 소문자·숫자·하이픈 40자 이내, 중복 불가 | 스크린샷 파일 이름에 쓰임 |
| `phase` | 예 | `install` `run` | `install`은 `network.install`(기본 허용 목록), `run`은 `network.run`(기본 차단)을 따름 |
| `run` | 예 | 셸 명령 | `sh -c`로 `/work/src`에서 실행 |
| `timeout` | 아니요 | `30s`, `5m` | 기본 5분. 넘으면 강제 종료되고 `timeout` |
| `expect` | 아니요 | 아래 표 | 없으면 종료 코드 0만 확인 |
| `capture` | 아니요 | `terminal` `claude` `browser` `none` | 기본 `none`. `run` 단계에만 의미가 있음. [캡처 종류](#캡처-종류) 참고 |
| `browser` | `capture: browser`일 때 | 객체 | 포트와 열 페이지. 아래 참고 |
| `caption` | 아니요 | 한 줄 | `usage.md` 제목과 카드뉴스 스텝 설명으로 쓰임 |

`run` 단계는 1~5개여야 합니다. `install` 단계 개수는 제한이 없습니다.

**`expect`**

| 키 | 의미 |
| --- | --- |
| `exit` | 종료 코드가 이 값과 같아야 함 (기본 0). 실패를 시연하려면 `1` 등으로 지정 |
| `stdout_contains` | 색상 코드를 지운 출력에 이 문자열이 있어야 함 |
| `file_exists` | 단계가 끝난 뒤 이 경로가 있어야 함. 상대 경로는 `/work/src` 기준 |
| `page_contains` | `capture: browser`에서만. 페이지 하나 이상의 보이는 텍스트에 이 문자열이 있어야 함 |

`stdout_contains`가 보는 범위가 단계마다 다릅니다. `capture: "terminal"`과 `"none"`인 `run` 단계는 가상 터미널에서 돌기 때문에 표준 오류도 합쳐져 있습니다. `install` 단계와 `capture: "claude"` 단계는 표준 출력만 봅니다. `capture: "browser"` 단계의 출력은 포트 대기 결과(`listening on N`)뿐이므로, 페이지는 `page_contains`로 확인합니다. 각 스트림은 최대 2MB까지만 보관합니다.

**실행 환경**

| 항목 | 값 |
| --- | --- |
| 작업 폴더 | `/work/src` (저장소, 쓰기 가능) |
| 쓰기 가능한 곳 | `/work` (볼륨, 4GB: 파일 하나는 4GB 초과 불가, 전체는 실행 중 감시), `/tmp` (512MB), `/home/sbx` (1GB) |
| 사용자 | `sbx` (uid 10001), 호스트 이름 `sandbox` |
| 터미널 (`run` 단계) | 100열 × 30행, `TERM=xterm-256color`, `FORCE_COLOR=1` |
| 프록시 변수 | `HTTP(S)_PROXY`·`http(s)_proxy`, `NODE_USE_ENV_PROXY=1`(Node 내장 `fetch`·`http`도 프록시를 따름). 프록시가 없는 단계에서는 이름 조회부터 실패 |
| 단계 사이에 유지되는 것 | 위 세 위치의 파일 전부 (같은 컨테이너에서 이어서 실행) |

### 캡처 종류

| `capture` | 단계가 하는 일 | 스크린샷 |
| --- | --- | --- |
| `terminal` | 100×30 가상 터미널에서 명령 실행 | 터미널 출력. 긴 출력은 화면 행 단위로 접고, 프롬프트와 종료 줄은 항상 남김 |
| `claude` | `claude -p … --output-format stream-json --verbose` 실행 | Claude 세션: 모델과 불러온 스킬, 도구 호출, 응답, 오류, 결과. `usage.md`에도 같은 요약이 들어감 |
| `browser` | 명령을 **백그라운드로** 시작하고 `browser.port`가 연결을 받을 때까지 기다림 | 페이지마다 한 장. 샌드박스 내부 네트워크에 붙은 캡처 컨테이너의 브라우저가 찍음 |
| `none` | 명령 실행 | 없음 |

**`browser`**

```json
{ "id": "auth-example", "phase": "run", "run": "node examples/auth/index.js", "capture": "browser",
  "browser": {
    "port": 3000,
    "pages": [
      { "path": "/login", "wait_for": "form" },
      { "path": "/login", "wait_for": "form",
        "actions": [ { "fill": ["#username", "tj"] }, { "fill": ["#password", "foobar"] }, { "click": "input[type=submit]" } ] }
    ]
  },
  "expect": { "page_contains": "Authenticated as tj" } }
```

| 필드 | 값 |
| --- | --- |
| `port` | 샌드박스 안에서 서버가 듣는 포트 (1-65535). 단계 제한 시간 안에(최대 120초) 포트가 열리면 첫 검사를 통과 |
| `pages[]` | 페이지 1~5개. 각 페이지는 `path`에서 새로 열림 (`/`로 시작해야 함) |
| `pages[].wait_for` | 선택. 기다릴 CSS 선택자 (10초) |
| `pages[].actions` | 선택. 순서대로 `{"click": sel}`, `{"fill": [sel, text]}`, `{"press": [sel, key]}` |

포트가 열리고, 모든 페이지가 HTTP 상태 400 미만으로 열리고, `page_contains`(지정했다면)가 페이지 하나 이상에 있으면 통과입니다. 페이지별 결과는 `logs/browser.json`에 있습니다. 서버는 샌드박스를 지울 때까지 계속 돕니다. 실행 단계 네트워크 규칙은 그대로 적용됩니다. `run.mode: none`이면 앱은 샌드박스 밖 어디에도 닿지 못합니다.

### `capture`

| 필드 | 기본값 | 값 |
| --- | --- | --- |
| `presets` | `["raw"]` | v0.1은 `raw`만 |
| `theme` | `dark` | `dark` `light` |

## 작성 요령

1. **설치는 매니페스트를 따릅니다.** README의 설치 문구보다 `package.json`·`pyproject.toml`이 정확합니다. README에 `curl … | sh`만 있어도 레지스트리 패키지가 있으면 그쪽을 씁니다.
2. **저장소에서 설치합니다.** 고정한 커밋을 평가하려면 레지스트리 최신판(`npm install -g 이름`)보다 `npm install -g .`·`pip install .`이 맞습니다. 레지스트리 판을 쓰면 버전을 고정합니다 (`이름@1.6.0`).
3. **첫 시연은 `--help`나 `--version`입니다.** 실패하기 어려운 단계가 하나 있어야 "설치는 됐고 기능이 실패했다"를 구분할 수 있습니다.
4. **시연은 3~5개, 각각 하나의 기능만 보여 줍니다.** 각 단계의 `caption`은 카드 한 장의 설명이 됩니다.
5. **입력 파일은 단계 안에서 만듭니다.** 실행 단계는 기본적으로 네트워크가 없으므로 예제 파일을 받아 올 수 없습니다. `printf '# 제목\n본문\n' > /tmp/sample.md`처럼 만들거나 저장소 안의 예제를 씁니다.
6. **`expect`는 구체적으로 씁니다.** 종료 코드만 보면 "아무것도 안 하고 0으로 끝난" 경우도 통과합니다. 출력의 핵심 단어나 생성 파일을 함께 확인하세요.
7. **설치 단계에서 네트워크가 필요한 일은 모두 끝냅니다.** 실행 중에 모델·데이터를 내려받는 도구는 설치 단계에서 미리 받는 명령을 넣습니다. 실행 중 외부 API가 꼭 필요하면 `run.mode: allowlist`로 그 도메인만 열고, 도메인을 특정할 수 없을 때만 `open`을 씁니다. 시연을 `install` 단계에 넣어 네트워크를 쓰지 마세요. 그 단계가 실패하면 모든 시연이 건너뛰어집니다.

## 예시

### Node CLI

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source": { "repo": "https://github.com/piuccio/cowsay", "commit": "eef317a302d025e3f31787566727c49eaee43648", "license": "MIT" },
  "kind": "cli",
  "sandbox": { "image": "base-node", "limits": { "cpus": 2, "memory": "2g", "timeout_total": "15m" } },
  "network": { "install": { "mode": "allowlist", "profiles": ["npm", "github"] }, "run": { "mode": "none" } },
  "steps": [
    { "id": "install", "phase": "install", "run": "npm install --no-audit --no-fund && npm install -g .", "timeout": "5m" },
    { "id": "hello", "phase": "run", "run": "cowsay hello", "capture": "terminal",
      "caption": "기본 사용: 소가 말하게 하기", "expect": { "exit": 0, "stdout_contains": "hello" } },
    { "id": "dragon", "phase": "run", "run": "cowsay -f dragon 샌드박스에서 실행 중", "capture": "terminal",
      "caption": "-f 옵션으로 캐릭터 바꾸기", "expect": { "exit": 0, "stdout_contains": "샌드박스" } }
  ],
  "capture": { "presets": ["raw"], "theme": "dark" }
}
```

### Python CLI

`tests/e2e_python.json`의 일부입니다. Podman에서 `verified`로 확인했습니다 (`examples/python-tabulate@268615a`).

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source": { "repo": "https://github.com/astanin/python-tabulate", "commit": "268615a5c27dc40e5c22454c07b44d5c50410da0", "license": "MIT" },
  "kind": "cli",
  "sandbox": { "image": "base-python", "limits": { "cpus": 2, "memory": "2g", "timeout_total": "15m" } },
  "network": { "install": { "mode": "allowlist", "profiles": ["pypi"] }, "run": { "mode": "none" } },
  "steps": [
    { "id": "install", "phase": "install", "run": "pip install --no-cache-dir --no-warn-script-location .", "timeout": "10m" },
    { "id": "help", "phase": "run", "run": "tabulate --help", "capture": "terminal",
      "caption": "도움말", "expect": { "exit": 0, "stdout_contains": "Usage: tabulate" } },
    { "id": "csv-markdown", "phase": "run", "capture": "terminal",
      "run": "printf 'lang,stars\\nPython,3\\nRust,2\\n' | tabulate -r csv -1 -f github",
      "caption": "CSV를 마크다운 표로", "expect": { "exit": 0, "stdout_contains": "| Python" } },
    { "id": "html-file", "phase": "run", "capture": "terminal",
      "run": "printf 'a b\\n1 2\\n' | tabulate -1 -f html -o table.html && cat table.html",
      "caption": "-o로 HTML 파일 저장", "expect": { "exit": 0, "file_exists": "table.html", "stdout_contains": "<table>" } }
  ]
}
```

- `pip install .`은 빌드 의존성(이 저장소는 `flit_scm`)도 PyPI에서 받으므로 `pypi` 프로필이 필요합니다. 버전은 샌드박스에 받은 저장소의 git 정보로 정해집니다(`0.10.1.dev79+g268615a5c`).
- `PIP_USER=1`, `PYTHONUSERBASE=/work/.global`이 기본이라 명령은 `/work/.global/bin`에 설치되고 이름만으로 실행됩니다.
- 입력 데이터는 `printf … |`로 단계 안에서 만듭니다.

> [!TIP]
> JSON 문자열 안의 `\n`은 `\\n`으로 써야 셸에 `\n`이 전달됩니다.

### 실행할 수 없는 도구

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source": { "repo": "https://github.com/<owner>/<gpu-tool>", "commit": "<40자리>" },
  "requires": ["gpu"],
  "sandbox": { "image": "base-python" },
  "steps": [ { "id": "help", "phase": "run", "run": "tool --help" } ]
}
```

실행 없이 `unverified` 리포트만 만들어집니다. 카드뉴스에서는 "공식 문서 기준"으로만 소개합니다.

## 위험 항목과 승인 플래그

`sbx validate`는 아래 항목을 오류가 아닌 경고로 표시합니다. `sbx run`은 해당 플래그가 있어야 진행합니다.

| 경고 | 조건 | 플래그 |
| --- | --- | --- |
| 전체 외부망 허용 | `network.install.mode` 또는 `network.run.mode`가 `open` | `--allow-open` |
| 실행 단계 도메인 허용 | `network.run.mode`가 `allowlist` | `--allow-run-hosts` |
| 원격 스크립트 실행 | `run`에 `curl … \| sh`, `wget … \| bash`, `bash <(curl …)` 형태 | `--allow-pipe-install` |
| 실제 키 주입 | `--env-file` 사용 (`sbx validate`가 아니라 `sbx run`에서 표시) | `--allow-secrets` |
| 프로필 밖 도메인 | `install.extra_hosts` 사용 | `--allow-extra-hosts` |

---

<sub>[← README](../../README.ko.md) · [English](../plan.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · **계획 작성** · [결과물](output.md) · [보안](security.md) · [문제 해결](troubleshooting.md) · [개발](development.md)</sub>
