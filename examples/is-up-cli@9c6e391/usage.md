# is-up-cli 사용법

- 저장소: https://github.com/sindresorhus/is-up-cli @ `9c6e39128b1674507fe3cba1bdef0dd876c7d2a9`
- 판정: **failed** — 설치 단계 실패로 시연하지 못함
- 실행 환경: podman 6.0.1, 런타임 default, 네트워크 설치 `allowlist:npm,github,isitup.org` / 실행 `none`

## install

```sh
$ npm install --omit=dev --no-audit --no-fund && npm install -g .
```


## 확인하지 못한 것

- `live-check` (timeout): 제한 시간 초과

```
$ node -v; curl -sS -m 15 -o /dev/null -w 'isitup.org HTTP %{http_code}\n' https://isitup.org/sindresorhus.com.json; NODE_USE_ENV_PROXY=1 is-up sindresorhus.com
v22.23.5
sh: 1: curl: not found
(node:49) [UNDICI-EHPA] Warning: EnvHttpProxyAgent is experimental, expect them to change at any time.
(Use `node --trace-warnings ...` to show where the warning was created)
```

- `help` (skipped): 설치 실패

```
$ is-up --help

```

- `version` (skipped): 설치 실패

```
$ is-up --version

```

- `no-arg` (skipped): 설치 실패

```
$ is-up; test $? -eq 1

```
