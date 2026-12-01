# 🔒 보안 모델

<sub>[← README](../../README.ko.md) · [English](../security.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · [결과물](output.md) · **보안** · [문제 해결](troubleshooting.md) · [개발](development.md)</sub>

> [!NOTE]
> 영문 문서가 기준이고 이 문서는 번역본입니다. 실행기 출력과 생성 파일(`report.html`, `usage.md`)은 영어로 나옵니다.

> [!IMPORTANT]
> 전제는 **"평가 대상 저장소는 악성일 수 있다"** 입니다. 설치 스크립트가 임의 코드를 실행하고, 문서에 에이전트를 속이는 문장이 들어 있을 수 있다고 봅니다. 이 도구는 악성 여부를 판정하지 않습니다. 악성이어도 호스트가 안전하도록 가둘 뿐입니다.

## 위협과 통제

| 위협 | 통제 |
| --- | --- |
| 설치·실행 코드가 호스트 파일을 읽거나 바꿈 | 호스트 폴더를 마운트하지 않음. 저장소는 컨테이너 안에서만 받음 |
| 컨테이너 탈출 | 비루트(uid 10001), 모든 capability 제거, `no-new-privileges`, 읽기 전용 루트, 런타임 소켓 미마운트. 필요하면 `--runtime runsc\|kata` |
| 자격 증명 유출 | 호스트 환경 변수·SSH 키·클라우드 설정을 넘기지 않음. 키는 `--env-file`과 `--allow-secrets`로만 넣고, **실행 단계 명령**에만 전달함(`exec -e NAME`. 값은 명령줄이 아니라 실행기의 환경 변수로 전달). 설치 단계와 컨테이너 자체는 키를 보지 못함. 값은 단계 출력·`proxy.log`·`usage.md`·리포트·터미널/Claude 스크린샷에서 가려짐 |
| 외부로 데이터 전송, 채굴, 공격 발신 | 실행 단계는 네트워크 없음. 설치 단계는 허용 목록 프록시만 통과 |
| 자원 고갈 | CPU, 메모리, 프로세스 512개, tmpfs 크기, 단계별·전체 제한 시간, `/work` 사용량 검사, 단계마다 표준 출력과 표준 오류를 각각 최대 2MB까지만 보관(나머지는 버리고 표시) |
| 문서 속 지시문이 에이전트를 조종 | `SKILL.md` 규칙: 저장소 글은 데이터로만 취급, 호스트에서 실행하는 명령은 `sbx`뿐 |
| 결과물 파일에 악성 내용 | 꺼낼 때 일반 파일·허용 확장자(`.png .gif .json .md .txt .log`)·크기·PNG 시그니처 검사. 심볼릭 링크와 경로 이탈 거부 |
| 캡처 브라우저가 악성 페이지를 엶 | 브라우저는 보안 설정을 강화한 별도 컨테이너에서 실행. 터미널과 Claude 화면은 네트워크 없이 기록된 텍스트만 그림(HTML이 아니라 `textContent`로 넣음). 웹 앱은 샌드박스 내부 네트워크에만 붙고, 페이지마다 새 브라우저 탭을 씀 |
| 화면에 개인 정보가 찍힘 | 사용자·호스트 이름을 `sbx@sandbox`로, 경로를 `/work`로 고정 |

## 컨테이너 옵션

샌드박스와 캡처 컨테이너에 공통으로 붙는 옵션입니다.

```
--user 10001:10001 --cap-drop ALL --security-opt no-new-privileges
--read-only
--tmpfs /tmp:rw,exec,nosuid,size=512m,mode=1777
--tmpfs /home/sbx:rw,exec,nosuid,size=1g,mode=1777
--pids-limit 512 --memory <한도> --cpus <한도>
--hostname sandbox
--label sbx=1 --label sbx.run=<실행 ID>
```

샌드박스에만 붙는 것:

```
--network sbx-<ID>-int            # --internal 로 만든, 외부로 나가는 길이 없는 네트워크
-v sbx-<ID>-work:/work            # 이름 있는 임시 볼륨. 끝나면 삭제
```

프록시는 `--cap-drop ALL --read-only --user 65534 --memory 256m`로 띄웁니다. 캡처 컨테이너는 `--network none`입니다.

## 네트워크 2단계

```
설치 단계 (allowlist)
  [샌드박스] ── 내부 네트워크 ── [프록시] ── 외부 네트워크 ── 허용 도메인
             (외부로 나가는 길 없음)   (CONNECT 443, 정확한 호스트 이름만)

실행 단계 (none)
  [샌드박스] ── 내부 네트워크 ── (아무것도 없음)
```

1. **설치 단계**: 샌드박스는 내부 전용 네트워크에만 붙습니다. 같은 네트워크의 프록시가 프로필에 적힌 도메인만 통과시킵니다. 필터는 `^도메인$` 정확히 일치이고, HTTPS 터널은 443 포트만 열립니다.
2. **실행 단계**: 프록시 컨테이너를 지웁니다. 샌드박스에서 프록시 이름 조회부터 실패합니다.
3. **예외 `allowlist` (실행 단계)**: 실행 중 특정 외부 API가 필요할 때 그 도메인만 허용하는 프록시를 다시 붙입니다. 저장소 호스트는 자동으로 허용하지 않습니다. `--allow-run-hosts`가 필요하고, 리포트의 `network.run`에 `allowlist:<도메인>`으로 기록됩니다.
4. **예외 `open` (두 단계 모두)**: 모든 **공개 호스트 이름**을 허용하는 프록시를 붙입니다. IP 직접 지정, 점 없는 이름(`localhost`, 다른 컨테이너), 내부 이름(`*.internal`, `*.local` 등)은 거부하므로 `host.containers.internal`, LAN, `169.254.169.254`에는 닿지 않습니다. 샌드박스는 여전히 외부망에 직접 붙지 않으므로 HTTP와 443 포트만 나갑니다. `--allow-open`이 필요하고 리포트에 기록됩니다.

## 실측 결과

macOS(arm64), Podman 6.0.1 루트리스에서 `tests/e2e_isolation.json`과 수동 시험으로 확인했습니다.

| 시험 | 결과 |
| --- | --- |
| 설치 단계, 허용 도메인 (`registry.npmjs.org`) | 접속됨 |
| 설치 단계, 다른 도메인 (`example.com`) | 프록시 403 Filtered |
| 설치 단계, IP 직접 지정 (`1.1.1.1:443`) | 프록시 403 |
| 설치 단계, 접미사 위장 (`registry.npmjs.org.evil.com`) | 프록시 403 |
| 설치 단계, 443 외 포트 (`registry.npmjs.org:22`) | 프록시 403 |
| 설치 단계, 프록시를 거치지 않는 직접 접속 | `Network unreachable` |
| 실행 단계, 외부 직접 접속 | `ENETUNREACH` |
| 실행 단계 `allowlist`, 허용 도메인 | 접속됨 (`tests/e2e_run_allowlist.json`) |
| `open` 모드: 공개 호스트 / IP 직접 지정 / `169.254.169.254` / `host.containers.internal` / `localhost` | 접속됨 / 거부 / 거부 / 거부 / 거부 (`tests/e2e_open_mode.json`) |
| 설치 단계 / 실행 단계에서 `--env-file` 값 | 비어 있음 / 있음. 모든 결과 파일에서 가려짐 |
| `run.mode: none`에서 웹 UI 캡처 | 캡처 컨테이너가 내부 네트워크로 앱에 접속됨. 그 밖에는 닿지 않음 (`tests/e2e_web.json`) |
| 구독 토큰으로 샌드박스 안에서 Claude Code 실행 | 실행 단계에서 `api.anthropic.com`에만 접속됨. 결과물에 토큰이 없음 (`tests/e2e_claude_skill.json`) |
| 실행 단계 `allowlist`, 다른 도메인·저장소 호스트 | 차단 |
| 실행 단계 `allowlist`, 프록시 우회 직접 접속 | `ENETUNREACH` |
| 설치 단계 `open`, 임의 도메인 | 접속됨, 이어지는 실행 단계는 차단 |
| 실행 단계, 프록시 접속 | `ENOTFOUND` (프록시 없음) |
| `/`에 파일 쓰기 | `Read-only file system` |
| 권한 확인 | uid 10001, `CapEff: 0000000000000000` |
| `podman cp`로 심볼릭 링크 복사 | 링크를 따라가 대상 파일을 복사함 → `cp`를 쓰지 않고 tar 스트림 검사로 대체 |
| 실행 후 남은 자원 | 컨테이너·볼륨·네트워크 0개 |

격리 시험은 직접 다시 돌릴 수 있습니다. 시연 4단계가 모두 막혀야 정상이고, 그때 판정은 `failed`입니다.

```sh
scripts/sbx run tests/e2e_isolation.json --out /tmp/iso
```

## 알려진 한계

- **커널 공유.** 기본 런타임(runc·crun)은 호스트 커널을 공유합니다. 커널 취약점을 이용한 탈출은 막지 못합니다. macOS에서는 런타임 VM이 한 겹 더 있습니다. Linux에서 더 강한 격리가 필요하면 `--runtime runsc`(gVisor)나 `kata`를 쓰세요.
- **설치 단계의 허용 도메인 남용.** 허용된 레지스트리(npm 등)를 통한 데이터 유출이나 악성 패키지 설치는 막지 못합니다. 설치 단계에는 `--env-file` 값이 전혀 없으므로, 그 단계에서 사용자의 것이 유출될 일은 없습니다.
- **`/work` 디스크 한도는 사후 검사입니다.** 단계가 끝난 뒤 4GB를 넘었는지 확인하므로, 한 단계 안에서는 런타임 VM의 디스크를 채울 수 있습니다.
- **캐시.** 설치 단계에서 받은 패키지 메타데이터는 실행 단계에서도 캐시로 응답합니다. 실행 단계 시연이 네트워크 없이 돈 것은 맞지만, "새로 받아 왔다"는 뜻은 아닙니다.
- **실행 단계 네트워크와 키 주입.** `open`이나 `allowlist`를 키 주입과 함께 켜면 도구가 허용된 곳으로 키를 보낼 수 있습니다. `allowlist`면 그 도메인으로만 나갑니다. 한도를 걸어 둔 전용 키만 쓰세요.
- **Docker·nerdctl은 미실측입니다.** 같은 옵션을 쓰지만 위 표의 결과는 Podman에서만 확인했습니다.
- **`open` 모드와 DNS.** open 모드 필터는 호스트 이름을 기준으로 동작합니다. 사설 주소로 해석되는 공개 이름(예: `10.0.0.1.nip.io`)은 잡지 못합니다. 호스트를 지정할 수 있으면 언제나 `allowlist`를 쓰세요.
- **웹 UI 스크린샷은 가리지 않습니다.** 텍스트 출력만 가립니다. 웹 앱이 페이지에 키를 보여 주면 `shots/*.pN.raw.png`에 그대로 나옵니다.

## 사람 확인 지점

- 실행 전에 계획 전체(이미지, 명령, 네트워크, 백엔드)를 승인합니다.
- `open` 네트워크, 실행 단계 허용 도메인, `curl | sh` 설치, 실제 키 주입, 프로필 밖 도메인은 각각 따로 승인합니다. 실행기는 해당 `--allow-…` 플래그가 없으면 시작하지 않습니다.

---

<sub>[← README](../../README.ko.md) · [English](../security.md) · [사용 가이드](usage.md) · [스킬 예시](skill-examples.md) · [계획 작성](plan.md) · [결과물](output.md) · **보안** · [문제 해결](troubleshooting.md) · [개발](development.md)</sub>
