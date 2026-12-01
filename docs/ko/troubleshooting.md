# 🩺 문제 해결

<sub>[← README](../../README.ko.md) · [English](../troubleshooting.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · [결과물](output.md) · [보안](security.md) · **문제 해결** · [개발](development.md)</sub>

> [!NOTE]
> 영문 문서가 기준이고 이 문서는 번역본입니다. 실행기 출력과 생성 파일(`report.html`, `usage.md`)은 영어로 나옵니다.

실패하면 먼저 `report.html`의 "실패한 단계 출력"을 봅니다. 더 자세히 보려면 두 곳을 봅니다.

```sh
# 실패한 단계의 이유와 출력 끝부분
cd ~/sandbox-eval-results/<폴더>
python3 -c "
import json
for l in open('logs/steps.jsonl'):
    r = json.loads(l)
    if r['status'] != 'pass':
        print('#', r['attempt'], r['id'], r['reasons']); print((r['stdout'] + r['stderr'])[-1500:])"

# 프록시가 막은 도메인
grep -i filtered logs/proxy.log
```

## 실행기 단계

| 증상 | 원인 | 해결 |
| --- | --- | --- |
| `쓸 수 있는 컨테이너 런타임이 없음` | 런타임이 꺼져 있음 | `podman machine start` 또는 Docker Desktop 실행 후 `sbx detect` |
| `승인 필요: … → --allow-…` | 계획에 위험 항목이 있음 | 내용을 확인하고 해당 플래그를 붙임 |
| `오류: sandbox.image는 …` | 없는 이미지 이름 | `base-node` 또는 `base-python` |
| `이미지 빌드: …`에서 오래 멈춤 | 첫 실행. 캡처 이미지가 2.5GB | 기다림. 네트워크가 느리면 10분 이상 걸릴 수 있음 |
| `podman build 실패` | 이미지 레지스트리 접속 실패 | 호스트 네트워크 확인 후 재실행. 빌드된 이미지는 재사용됨 |
| `프록시가 뜨지 않음` | 런타임이 네트워크 두 개 동시 연결을 지원하지 않음 | `report.json`의 `error`와 함께 이슈로 남겨 주세요 (Docker 25 미만에서 예상) |
| `정리되지 않은 자원: …` | 삭제 중 런타임 오류 | `scripts/sbx gc` |

## 받기 단계 (`_fetch`)

| 증상 | 원인 | 해결 |
| --- | --- | --- |
| `저장소를 받지 못했거나 커밋이 다름` | 커밋이 기본 브랜치 기록에 없음 (다른 브랜치·포크) | 커밋을 `git ls-remote <주소>`로 다시 확인. 40자리 전체를 씀 |
| 같은 오류, 짧은 커밋 | 7자리 접두사가 여러 커밋과 겹침 | 40자리로 바꿈 |
| 비공개 저장소 | 자격 증명을 넘기지 않음 | 지원하지 않음 (의도된 동작) |

## 설치 단계

| 출력 | 원인 | 해결 |
| --- | --- | --- |
| `403 Filtered`, `ECONNREFUSED`, `getaddrinfo ENOTFOUND <도메인>` | 허용 목록에 없는 도메인 | `proxy.log`에서 도메인 확인 → 프로필 추가(`github` 등) 또는 `extra_hosts` + `--allow-extra-hosts` |
| `sh: 1: rollup: not found` 등 `npm install -g .`에서 빌드 도구 없음 | `prepare` 스크립트가 개발 의존성을 씀 | `npm install && npm install -g .` |
| `EACCES`, `Permission denied` (전역 설치) | 시스템 경로에 쓰려 함 | `npm install -g`·`pip install`은 `/work/.global`로 가도록 설정돼 있음. `sudo`, `--prefix /usr/local` 등을 빼세요 |
| `Read-only file system` | `/`, `/usr` 등에 쓰려 함 | `/work`, `/tmp`, `/home/sbx`만 쓰기 가능. 설치 경로를 바꾸는 옵션을 찾음 |
| `apt-get: … Permission denied` | 시스템 패키지가 필요함 | 지원하지 않음. 필요한 라이브러리가 있는 기본 이미지를 추가 ([개발 가이드](development.md#기본-이미지-추가)) |
| `wget: bad address`, `ENOTFOUND <도메인>`인데 `proxy.log`에 기록이 없음 | busybox `wget`이나 프록시를 지원하지 않는 HTTP 라이브러리(Node `got` 등). Node 내장 `fetch`·`http`는 `NODE_USE_ENV_PROXY=1`로 프록시를 따름 | 도구 문제. 다른 설치 방법을 찾거나 `failed`로 기록 |
| `Killed`, 종료 코드 137, 상태 `fail` | 메모리 한도 초과 | `limits.memory`를 늘림. 런타임 VM 메모리의 절반이 상한이므로 VM 메모리도 확인 |
| 상태 `timeout` | 단계 제한 시간 초과 | `timeout`을 늘림 (네이티브 빌드는 `15m` 이상) |
| `/work usage exceeded 4096MB (N MB), step stopped` | 단계가 `/work`에 4GB 넘게 씀 (의존성, 빌드 결과물, 데이터) | 한도는 고정입니다(`runner.py`의 `WORK_LIMIT_MB`). 부가 설치를 줄이거나 같은 단계에서 빌드 캐시를 지우세요 |
| `File size limit exceeded`, `EFBIG` | 파일 하나가 4GB에 도달 | 같은 한도를 커널이 파일 단위로 강제 |
| `node-gyp` 오류, `gcc: not found` | 네이티브 모듈 빌드 도구 없음 | 기본 이미지에 빌드 도구가 없음. 미리 빌드된 바이너리가 있는 버전을 쓰거나 이미지 추가 |

## 실행 단계

| 증상 | 원인 | 해결 |
| --- | --- | --- |
| `command not found` | 실행 파일 이름이 다르거나 설치 위치가 `PATH` 밖 | `package.json`의 `bin`, `pyproject.toml`의 `scripts` 확인. `ls /work/.global/bin`을 설치 단계에 넣어 확인 |
| `출력에 '…' 없음`인데 화면에는 보임 | 문자열이 색상 코드로 쪼개짐, 또는 대소문자 차이 | 색상 코드는 지운 뒤 비교함. 더 짧은 핵심 단어로 바꿈 |
| `ENOTFOUND`, `ENETUNREACH` | 실행 중 네트워크가 필요함 | 설치 단계에서 미리 받거나, `run.mode: allowlist` + `extra_hosts`로 그 도메인만 열고 `--allow-run-hosts`. 도메인을 특정할 수 없으면 `open` + `--allow-open` |
| 출력 줄바꿈이 이상함 | 터미널 폭 100열 고정 | 정상 동작. 스크린샷도 100열 기준 |
| `파일 … 없음` | `file_exists` 상대 경로는 `/work/src` 기준 | 경로 확인. `/tmp`에 만들었다면 절대 경로로 |
| 대화형 입력을 기다리다 `timeout` | 표준 입력이 없음 | `--yes`, `-y` 같은 비대화형 옵션을 쓰거나 `printf 'y\n' \| 명령` |

## 캡처

캡처가 실패해도 판정은 그대로입니다. `report.json`의 `capture_error`를 봅니다.

| 증상 | 원인 | 해결 |
| --- | --- | --- |
| `No module named 'playwright'` | 캡처 이미지가 구버전 | `images/capture/Containerfile`이 최신인지 확인. 내용이 바뀌면 자동 재빌드 |
| Chromium 실행 오류 | 메모리 부족 | 런타임 VM 메모리를 늘림 (캡처 컨테이너 한도 2GB) |
| `… N bytes of output dropped (limit 2097152) …` | 단계가 표준 출력이나 표준 오류에 2MB 넘게 출력함 | 정상적인 안전 한도. 명령 출력을 줄이거나, 대량 출력은 파일로 돌리고 `file_exists`로 확인 |
| 줄 끝이 `…`로 끝남 | 화면 3행보다 긴 줄은 화면을 읽기 쉽게 잘라 냄 | 정상 동작. 전체 출력은 `logs/steps.jsonl`에 있음 |
| `port N did not open` | 서버가 시작하지 못했거나, 다른 포트를 듣거나, 다른 인터페이스에만 바인딩함 | 단계 출력의 로그 끝부분을 확인. `browser.port`에서 `0.0.0.0`이나 `127.0.0.1`로 듣게 함 |
| `no page contains '…'` | 문자열이 페이지의 보이는 텍스트에 없거나, 동작이 기대대로 되지 않음 | 페이지 스크린샷을 확인. 늦게 뜨는 내용은 `wait_for`를 추가 |
| 페이지 결과에 `TimeoutError` | `wait_for` 선택자나 동작 대상이 나타나지 않음 | 스크린샷을 보며 선택자를 확인 |
| 웹 페이지에 스타일이 없음 | 페이지가 인터넷에서 CSS나 글꼴을 받는데 실행 단계가 막음 | `run.mode: none`에서는 정상 동작. 필요하면 `run.mode: allowlist`로 그 호스트를 허용 |
| 한글 사이가 벌어져 보임 | 터미널은 한글을 2칸으로 그림 | 정상 동작 |

## 그래도 안 되면

> [!TIP]
> 판정이 결과입니다. `failed`나 `partial`도 "이 환경에서 이렇게 해 보니 안 됐다"는 기록으로 쓸모가 있습니다. 재시도는 2회로 제한하고, 실패 이유는 `usage.md`의 "확인하지 못한 것"에 남습니다.

---

<sub>[← README](../../README.ko.md) · [English](../troubleshooting.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · [결과물](output.md) · [보안](security.md) · **문제 해결** · [개발](development.md)</sub>
