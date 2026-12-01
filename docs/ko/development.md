# 🧑‍💻 개발 가이드

<sub>[← README](../../README.ko.md) · [English](../development.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · [결과물](output.md) · [보안](security.md) · [문제 해결](troubleshooting.md) · **개발**</sub>

> [!NOTE]
> 영문 문서가 기준이고 이 문서는 번역본입니다. 실행기 출력과 생성 파일(`report.html`, `usage.md`)은 영어로 나옵니다.

## 코드 구조

```
scripts/
  sbx                 진입점. argparse로 하위 명령을 나눔
  sbxlib/
    oci.py            런타임 호출: detect, create, exec, start/stop_proxy, copy_out, destroy, gc
    plan.py           plan.json 검사, 위험 항목, 허용 도메인 계산, unverified 판단
    runner.py         실행 순서, 단계 실행, expect 평가, 로그 기록, 캡처 호출
    report.py         판정 계산, report.json·usage.md 생성
images/
  base-node/ base-python/   샌드박스 기본 이미지
  proxy/                    tinyproxy + 허용 목록 생성 스크립트
  capture/                  Playwright 이미지 + shoot.py + terminal.html + presets.json
profiles/                   네트워크 허용 목록 (한 줄에 호스트 하나)
tests/
  test_units.py             런타임 없이 도는 단위 시험
  e2e_cowsay.json           종단 시험 계획 (기대 판정 verified)
  e2e_python.json           Python(base-python) 종단 시험 (기대 판정 verified)
  e2e_isolation.json        격리 시험 계획 (기대 판정 failed)
  e2e_run_allowlist.json    실행 단계 허용 목록 시험 (기대 판정 verified, --allow-run-hosts)
  e2e_web.json              웹 UI 캡처: Express 예제에 로그인 (기대 판정 verified)
  e2e_open_mode.json        open 모드는 공개 호스트에만 닿음 (기대 판정 verified, --allow-open)
  e2e_claude_skill.json     샌드박스 안 Claude Code로 Claude 스킬 실행 (구독 토큰 필요)
examples/                   실제 평가 결과 폴더
docs/skill-examples.md      스킬 대화 예시
SKILL.md                    Claude 스킬 절차
```

원칙:

- Python 표준 라이브러리만 씁니다. 호스트에 필요한 것은 Python과 컨테이너 런타임뿐입니다.
- 런타임은 항상 인자 목록으로 호출합니다 (`subprocess.run([bin, …])`). 셸 문자열을 만들지 않습니다.
- 계획의 명령은 샌드박스 안에서만 `sh -c`로 실행됩니다.
- 판정 계산(`report.verdict`)과 파일 검사(`oci.safe_extract`)는 순수 함수라 런타임 없이 시험합니다.

## 실행 흐름 (`runner.run`)

```
validate ─▶ 승인 플래그 확인 ─▶ unverified면 리포트만 쓰고 끝
   │
   ▼
select backend ─▶ 이미지 준비 ─▶ create (네트워크 2개, 볼륨, 샌드박스)
   │
   ▼  try
start_proxy(install 허용 도메인, open이면 "*") ─▶ _fetch ─▶ install 단계들 ─▶ stop_proxy
   │                                                                             │
   │                  run.mode == allowlist면 start_proxy(run 허용 도메인), open이면 start_proxy("*")
   ▼
run 단계들 (tty) ─▶ capture (캡처 컨테이너, 네트워크 없음) ─▶ copy_out
   │
   ▼  finally
stop_proxy ─▶ destroy ─▶ leftovers 확인 ─▶ run.json 쓰기 ─▶ report.build
```

## 시험

```sh
# 단위 시험 (런타임 불필요, 1초 미만)
python3 -m unittest discover tests -v

# 종단 시험: verified, 남은 자원 0개가 나와야 함
scripts/sbx run tests/e2e_cowsay.json --out /tmp/e2e
podman ps -a --filter label=sbx=1        # 비어 있어야 함

# Python(base-python) 종단 시험: verified
scripts/sbx run tests/e2e_python.json --out /tmp/e2e-py

# 격리 시험: 시연 4단계 모두 fail, 판정 failed가 나와야 함
scripts/sbx run tests/e2e_isolation.json --out /tmp/iso

# 실행 단계 허용 목록: 허용 도메인만 통과, 판정 verified가 나와야 함
scripts/sbx run tests/e2e_run_allowlist.json --out /tmp/runallow --allow-run-hosts

# 런타임별 비교
scripts/sbx run tests/e2e_cowsay.json --out /tmp/e2e-docker --backend docker

# 웹 UI 캡처: verified, 로그인 전후 로그인 페이지 스크린샷
scripts/sbx run tests/e2e_web.json --out /tmp/web
```

단위 시험이 다루는 것:

| 대상 | 시험 |
| --- | --- |
| 계획 검사 | 정상 계획, 필드 오류 5종, 중복 id, `run` 단계 개수, 와일드카드 도메인 거부 |
| 위험 항목 | 설치·실행 `open`, `extra_hosts`, `curl \| sudo bash`, `bash <(wget …)` |
| 실행 단계 허용 목록 | 프로필·도메인 합치기, 저장소 호스트 제외, 도메인 없음·`none`인데 도메인 지정·와일드카드는 오류 |
| 판정 | 다섯 갈래 + 중단돼 기록이 빠진 단계가 `verified`를 막는지 |
| `usage.md` | 출력 속 ```` ``` ````가 코드 블록을 깨지 않는지, 실패한 명령이 본문에 없는지 |
| `copy_out` | 심볼릭 링크, `../`, 허용되지 않은 확장자, 가짜 PNG, 크기 초과 거부 |

## 확장하기

### 네트워크 프로필 추가

`profiles/<이름>.txt`에 정확한 호스트 이름을 한 줄에 하나씩 적습니다. `#`로 시작하는 줄은 무시합니다.

```
# profiles/crates.txt
crates.io
index.crates.io
static.crates.io
```

계획에서 `"profiles": ["crates"]`로 씁니다. 와일드카드는 지원하지 않습니다. 필요한 도메인은 실패한 실행의 `logs/proxy.log`에서 찾습니다.

### 기본 이미지 추가

`images/base-<이름>/Containerfile`을 만들면 계획의 `sandbox.image`에 바로 쓸 수 있습니다. 지켜야 할 것:

```dockerfile
FROM docker.io/library/golang:1.23-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -u 10001 -m -d /home/sbx sbx \
 && mkdir /work && chown 10001:10001 /work      # 빈 볼륨이 이 소유권을 물려받음
ENV GOPATH=/work/.global GOFLAGS=-modcacherw     # 설치물이 /work/.global/bin 으로 가도록
USER 10001
WORKDIR /work
```

- uid 10001 사용자와 10001 소유의 `/work`가 있어야 합니다.
- `git`, `sh`, `timeout`(coreutils), `tar`, `du`, `stty`가 있어야 합니다. Debian 계열이면 기본으로 들어 있습니다.
- 전역 설치물이 `/work/.global/bin`에 놓이도록 환경 변수를 맞춥니다. 실행기가 `PATH` 맨 앞에 이 경로를 넣습니다.
- 알맞은 네트워크 프로필도 같이 추가합니다.

### 캡처 프리셋 추가 (v0.2 예정)

`images/capture/presets.json`에 항목을 추가하고, `plan.py`의 프리셋 검사(`{"raw"}`)와 `runner.capture`의 `"preset": "raw"`를 함께 고칩니다.

```json
"card": { "width": 1080, "height": 1350, "scale": 2, "cols": 48, "maxRows": 28, "fontSize": 18 }
```

`card`처럼 좁은 프리셋은 실행 단계의 `stty cols`도 같은 폭으로 맞춰야 줄바꿈이 일치합니다. 지금은 `oci.Sandbox.exec`의 `size=(100, 30)`으로 고정돼 있습니다.

### 런타임 드라이버 추가 (KVM 등)

지금은 드라이버가 `oci.Sandbox` 하나뿐이라 공통 인터페이스 파일을 따로 두지 않았습니다. 두 번째 드라이버를 만들 때 아래 메서드를 같은 이름·반환 형식으로 구현하고, `runner.run`에서 백엔드 이름에 따라 클래스를 고르게 합니다.

| 메서드 | 반환 |
| --- | --- |
| `ensure_image(tag, ctx)` | 이미지 ID |
| `create(image, memory, cpus, env_file)` | 없음 |
| `exec(cmd, timeout, tty, workdir, container, input)` | `{exit, stdout, stderr, seconds, timeout}` |
| `start_proxy(hosts)` / `stop_proxy()` | 없음 / 프록시 로그 문자열 |
| `start_capture(image)` | 없음 |
| `copy_out(container, path, dest)` | `(기록한 파일, 거부 목록)`. `oci.safe_extract`를 재사용 |
| `destroy()` | 남은 자원 목록 |

### 런타임별 차이 흡수

Docker·nerdctl에서 옵션 차이가 나오면 `oci.py`에서 `self.bin`으로 분기합니다. 미리 알려진 후보:

- 프록시 생성 시 `--network`를 두 번 쓰는 것: Docker 25 이상, nerdctl, Podman에서 지원하는 것으로 알려져 있으나 Podman에서만 확인했습니다.
- `info --format json`의 필드 이름: `_info()`가 Podman(`host`)과 Docker 계열(`ServerVersion`)을 나눠 읽습니다.

## 플러그인 패키징

저장소 루트는 스킬이면서 Claude Code 플러그인입니다.

- `.claude-plugin/plugin.json`은 `"skills": ["./"]`로 플러그인을 선언합니다. 그래서 루트의 `SKILL.md`가 플러그인의 스킬이 되고, `scripts/`, `images/`, `profiles/`가 그 옆에 있습니다.
- `.claude-plugin/marketplace.json`은 그 플러그인을 목록에 올립니다. 그래서 `/plugin marketplace add spro1/sandbox-eval`이 됩니다.
- `.claude-plugin/icon.png`는 목록 아이콘입니다(1024×1024).

릴리스 전에 두 매니페스트를 검사합니다.

```sh
claude plugin validate .
claude plugin validate .claude-plugin/marketplace.json
```

`version`은 두 매니페스트와 `CHANGELOG.md`에서 함께 올립니다.

## 알려진 단축 구현

`grep -rn "shortcut:" scripts images`로 목록을 볼 수 있습니다.

| 위치 | 한계 | 고칠 시점 |
| --- | --- | --- |
| `runner.py` `WORK_LIMIT_MB` | `/work` 한도는 단계가 끝난 뒤 검사 | 런타임이 볼륨 크기 제한을 지원하는지 확인 후 |

---

<sub>[← README](../../README.ko.md) · [English](../development.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · [결과물](output.md) · [보안](security.md) · [문제 해결](troubleshooting.md) · **개발**</sub>
