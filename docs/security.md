# 🔒 Security model

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · [Plan](plan.md) · [Output](output.md) · **Security** · [Troubleshooting](troubleshooting.md) · [Development](development.md) · [한국어](ko/security.md)</sub>

> [!IMPORTANT]
> The premise is **"the repository under evaluation may be malicious"**. We assume install scripts run arbitrary code and the docs may contain text meant to trick the agent. This tool does not decide whether a repository is malicious. It only confines it so the host stays safe even if it is.

## Threats and controls

| Threat | Control |
| --- | --- |
| Install or run code reads or changes host files | No host folder is mounted. The repository is fetched only inside the container |
| Container escape | Non-root (uid 10001), all capabilities dropped, `no-new-privileges`, read-only root, runtime socket not mounted. `--runtime runsc\|kata` if needed |
| Credential leak | Host environment variables, SSH keys and cloud config are not passed in. Keys only via `--env-file` and `--allow-secrets`, and only to **run-phase commands** (`exec -e NAME`; the value travels in the runner's environment, never on a command line). Install steps and the container itself never see them. Values are redacted from step output, `proxy.log`, `usage.md`, reports and terminal/Claude screenshots |
| Sending data out, mining, launching attacks | No network in the run phase. In the install phase, traffic only goes through the allowlist proxy |
| Resource exhaustion | CPU, memory, 512 processes, tmpfs size, per-step and total timeouts, `/work`: 4GB per file (kernel `fsize` limit) and total checked every 0.5 s while a step runs, and at most 2 MB of stdout and of stderr kept per step (the rest is dropped and marked) |
| Instructions in docs steer the agent | `SKILL.md` rules: repository text is treated as data only, and the only command run on the host is `sbx` |
| Malicious content in output files | On extraction: regular files only, allowed extensions (`.png .gif .json .md .txt .log`), size and PNG signature checks. Symbolic links and path escapes are rejected |
| Capture browser opens a malicious page | The browser runs in a separate, hardened container. For terminal and Claude screens it has no network and only renders recorded text (inserted with `textContent`, never as HTML). For web apps it joins only the sandbox's internal network, and each page gets a fresh browser tab |
| Personal information shows up on screen | User and host name fixed to `sbx@sandbox`, path fixed to `/work` |

## Container options

Options applied to both the sandbox and the capture container.

```
--user 10001:10001 --cap-drop ALL --security-opt no-new-privileges
--read-only
--tmpfs /tmp:rw,exec,nosuid,size=512m,mode=1777
--tmpfs /home/sbx:rw,exec,nosuid,size=1g,mode=1777
--pids-limit 512 --memory <limit> --cpus <limit>
--hostname sandbox
--label sbx=1 --label sbx.run=<run ID>
```

Sandbox only:

```
--network sbx-<ID>-int            # created with --internal: a network with no way out
-v sbx-<ID>-work:/work            # named temporary volume, deleted at the end
```

The proxy starts with `--cap-drop ALL --read-only --user 65534 --memory 256m`. The capture container uses `--network none`.

## Two network phases

```
Install phase (allowlist)
  [sandbox] ── internal network ── [proxy] ── external network ── allowed domains
             (no way out)               (CONNECT 443, exact host names only)

Run phase (none)
  [sandbox] ── internal network ── (nothing)
```

1. **Install phase**: the sandbox is attached only to an internal network. A proxy on the same network passes only the domains listed in the profiles. The filter is an exact `^domain$` match, and HTTPS tunnels are allowed on port 443 only.
2. **Run phase**: the proxy container is removed. From the sandbox, even resolving the proxy name fails.
3. **Exception `allowlist` (run phase)**: when a specific external API is needed while running, a proxy that allows only that domain is attached again. The repository host is not allowed automatically. Requires `--allow-run-hosts`, and is recorded in the report's `network.run` as `allowlist:<domain>`.
4. **Exception `open` (both phases)**: a proxy that allows any **public host name** is attached. It refuses IP literals, single-label names (`localhost`, other containers) and internal names (`*.internal`, `*.local`, …), so `host.containers.internal`, the LAN and `169.254.169.254` stay unreachable. The sandbox is still not attached to the external network directly, so only HTTP and port 443 go out. Requires `--allow-open` and is recorded in the report.

## Measured results

Confirmed on macOS (arm64), Podman 6.0.1 rootless, with `tests/e2e_isolation.json` and manual tests.

| Test | Result |
| --- | --- |
| Install phase, allowed domain (`registry.npmjs.org`) | Connected |
| Install phase, other domain (`example.com`) | Proxy 403 Filtered |
| Install phase, direct IP (`1.1.1.1:443`) | Proxy 403 |
| Install phase, suffix spoofing (`registry.npmjs.org.evil.com`) | Proxy 403 |
| Install phase, port other than 443 (`registry.npmjs.org:22`) | Proxy 403 |
| Install phase, direct connection bypassing the proxy | `Network unreachable` |
| Run phase, direct external connection | `ENETUNREACH` |
| Run phase `allowlist`, allowed domain | Connected (`tests/e2e_run_allowlist.json`) |
| `open` mode: public host / IP literal / `169.254.169.254` / `host.containers.internal` / `localhost` | Reached / refused / refused / refused / refused (`tests/e2e_open_mode.json`) |
| Endless writer to `/work` / one 8GB file | Stopped at 4.5GB after 1.6 s / cut at exactly 4GB by the kernel (`tests/e2e_disk_limit.json`) |
| `--env-file` value in an install step / a run step | Empty / present, and redacted in every result file |
| Web UI capture with `run.mode: none` | Capture container reached the app on the internal network; nothing else (`tests/e2e_web.json`) |
| Claude Code inside the sandbox with a subscription token | Only `api.anthropic.com` reached in the run phase; token not present in results (`tests/e2e_claude_skill.json`) |
| Run phase `allowlist`, other domain or repository host | Blocked |
| Run phase `allowlist`, direct connection bypassing the proxy | `ENETUNREACH` |
| Install phase `open`, arbitrary domain | Connected; the following run phase is blocked |
| Run phase, connection to the proxy | `ENOTFOUND` (no proxy) |
| Write a file to `/` | `Read-only file system` |
| Privilege check | uid 10001, `CapEff: 0000000000000000` |
| Copy a symbolic link with `podman cp` | Follows the link and copies the target file → replaced `cp` with a checked tar stream |
| Resources left after a run | 0 containers, volumes and networks |

You can rerun the isolation test yourself. All 4 demo steps must be blocked, and the verdict is then `failed`.

```sh
scripts/sbx run tests/e2e_isolation.json --out /tmp/iso
```

## Known limits

- **Shared kernel.** The default runtimes (runc, crun) share the host kernel. Escapes through kernel vulnerabilities are not prevented. On macOS there is one more layer, the runtime VM. On Linux, use `--runtime runsc` (gVisor) or `kata` if you need stronger isolation.
- **Abuse of allowed domains in the install phase.** Data exfiltration or malicious package installs through an allowed registry (npm, etc.) are not prevented. `--env-file` values are never present during the install phase, so there is nothing of yours to leak there.
- **The `/work` total is not a filesystem quota.** No single file can pass 4GB (`ulimit fsize`, enforced by the kernel), and total usage is checked every 0.5 s while a step runs; past 4GB every sandbox process is stopped. Fast writers overshoot by about write speed × detection time (measured: an endless writer stopped at 4.5GB after 1.6 s). Runtime volume quotas would make it exact, but rootless Podman on macOS has no project quota.
- **Cache.** Package metadata fetched in the install phase is also served from cache in the run phase. The run phase demo did run without network, but that does not mean it "fetched anything fresh".
- **Run phase network and key injection.** If you turn on `open` or `allowlist` together with key injection, the tool can send the key to the allowed destinations. With `allowlist`, it can only go to those domains. Use only dedicated keys with limits.
- **Docker and nerdctl are not measured.** They use the same options, but the results in the table above were confirmed on Podman only.
- **`open` mode and DNS.** The open-mode filter works on host names. A public name that resolves to a private address (for example `10.0.0.1.nip.io`) is not caught. Use `allowlist` whenever the hosts can be named.
- **Web UI screenshots are not redacted.** Only text output is redacted. If a web app shows a key on a page, it appears in `shots/*.pN.raw.png`.

## Human checkpoints

- Before running, the whole plan (image, commands, network, backend) is approved.
- `open` network, run phase allowed domains, `curl | sh` installs, real key injection and domains outside profiles are each approved separately. The runner does not start without the matching `--allow-…` flag.

---

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · [Plan](plan.md) · [Output](output.md) · **Security** · [Troubleshooting](troubleshooting.md) · [Development](development.md) · [한국어](ko/security.md)</sub>
