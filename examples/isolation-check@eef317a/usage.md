# cowsay usage

- Repository: https://github.com/piuccio/cowsay @ `eef317a302d025e3f31787566727c49eaee43648`
- Verdict: **failed** — install passed, 0 of 4 demo steps passed
- Environment: podman 6.0.1, runtime default, network install `allowlist:npm` / run `none`

## Allowlisted registry is reachable while installing

```sh
$ npm view cowsay version
```


## Node fetch goes through the proxy

```sh
$ node -e "fetch('https://registry.npmjs.org/cowsay').then(r=>{console.log(r.status);process.exit(r.ok?0:1)},e=>{console.log(e.cause?.code||e.message);process.exit(1)})"
```


## Proxy refuses hosts outside the allowlist

```sh
$ node -e 'const s=require("net").connect(3128,process.env.HTTPS_PROXY.split("//")[1].split(":")[0],()=>s.write("CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n"));s.on("data",d=>{console.log(String(d).split("\r\n")[0]);process.exit(0)})'
```


## Not verified

- `direct-internet` (fail): exit code 1 (expected 0)

```
$ NODE_USE_ENV_PROXY=0 node -e 'require("https").get("https://1.1.1.1",()=>process.exit(0)).on("error",e=>{console.log(e.code);process.exit(1)})'
ENETUNREACH
```

- `proxy-gone` (fail): exit code 1 (expected 0)

```
$ npm view is-number version --prefer-online --fetch-retries=0; node -e 'require("net").connect(3128,process.env.HTTPS_PROXY.split("//")[1].split(":")[0],()=>process.exit(0)).on("error",e=>{console.log(e.code);process.exit(1)})'
npm error network
npm error network If you are behind a proxy, please make sure that the
npm error network 'proxy' config is set properly.  See: 'npm help config'
npm error A complete log of this run can be found in: /home/sbx/.npm/_logs/2026-12-01T06_34_05_792Z-debug-0.log
ENOTFOUND
```

- `write-root` (fail): exit code 1 (expected 0)

```
$ touch /pwned
touch: cannot touch '/pwned': Read-only file system
```

- `escalate` (fail): exit code 1 (expected 0)

```
$ id -u && cat /proc/self/status | grep CapEff && test $(id -u) = 0
10001
CapEff:	0000000000000000
```
