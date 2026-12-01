# 🗂 평가 예시

<sub>[← README](../README.md) · [스킬 사용 예시](../docs/skill-examples.md) · [결과물과 판정](../docs/output.md)</sub>

실제 평가한 결과 폴더입니다 (2026-12-01, macOS arm64, Podman 6.0.1 루트리스). `slugify-cli`와 `is-up-cli`는 Claude Code에서 스킬로 평가했습니다. 사람은 저장소 주소를 주고 계획을 승인하기만 했고, 분석·계획 작성·실행·재시도는 Claude가 `SKILL.md` 절차대로 했습니다.

| 폴더 | 판정 | 요약 |
| --- | --- | --- |
| [`slugify-cli@9d7cc5e`](slugify-cli@9d7cc5e/usage.md) | 🟢 `verified` | 첫 시도에 설치와 시연 4단계 모두 통과. 스크린샷 4장 |
| [`python-tabulate@268615a`](python-tabulate@268615a/usage.md) | 🟢 `verified` | `base-python` 이미지 검증. `pip install .`(빌드 의존성 포함)과 시연 5단계 통과. 표 스크린샷 5장 |
| [`is-up-cli@9c6e391`](is-up-cli@9c6e391/usage.md) | 🔴 `failed` | 설치는 됐지만 핵심 기능이 외부 API(`isitup.org`)에 의존함. 2회 시도 후 실패로 기록 |

각 폴더의 `report.html`을 브라우저로 열면 요약 페이지를 볼 수 있습니다. GitHub에서는 `usage.md`가 바로 보입니다.

## 볼 것

**slugify-cli**: 정상 흐름입니다. `usage.md`에는 통과한 명령과 출력만 실렸습니다.

**python-tabulate**: Python 도구 예시입니다. `tests/e2e_python.json`을 실행기로 직접 돌렸습니다(스킬 대화 없이). `attempts`가 2인 것은 캡처의 줄 간격을 고친 뒤 스크린샷을 다시 찍었기 때문이고, 계획은 바꾸지 않았습니다.

**is-up-cli**: 실패를 어떻게 기록하는지 보여 줍니다.

- 1차: 도구의 HTTP 라이브러리(`got`)가 프록시 환경 변수를 따르지 않아 `ENOTFOUND`
- 2차: `--note`로 수정 내용을 남기고 다시 실행. 프록시는 연결됐지만 60초 동안 응답이 없어 `timeout`
- `report.json`의 `attempts`, `plan_changes`, `logs/proxy.log`에 과정이 남습니다
- 이 평가 중에 계획 작성 실수도 드러났습니다. 시연을 `install` 단계에 넣어 나머지 시연이 모두 건너뛰어졌습니다. 이후 `SKILL.md`에 "install 단계에는 설치만" 규칙과 실행 단계 `allowlist` 모드를 추가했습니다. 지금 평가하면 `live-check`를 실행 단계에 두고 `isitup.org`만 엽니다
- 대화 전문은 [스킬 사용 예시](../docs/skill-examples.md#2-위험-항목은-따로-묻는다)에 있습니다

## 다시 만들기

```
> https://github.com/sindresorhus/slugify-cli 이거 샌드박스에서 직접 돌려보고 검증해줘
```

또는 각 폴더의 `plan.json`으로 직접 실행합니다.

```sh
scripts/sbx run examples/slugify-cli@9d7cc5e/plan.json --out /tmp/sbx
```
