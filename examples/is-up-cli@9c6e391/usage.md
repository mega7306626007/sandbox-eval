# is-up-cli usage

- Repository: https://github.com/sindresorhus/is-up-cli @ `9c6e39128b1674507fe3cba1bdef0dd876c7d2a9`
- Verdict: **failed** — install phase failed, demo steps not run
- Environment: podman 6.0.1, runtime default, network install `allowlist:npm,github,isitup.org` / run `none`

## install

```sh
$ npm install --omit=dev --no-audit --no-fund && npm install -g .
```


## Not verified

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
