# 🧑‍💻 Development guide

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · [Plan](plan.md) · [Output](output.md) · [Security](security.md) · [Troubleshooting](troubleshooting.md) · **Development** · [한국어](ko/development.md)</sub>

To contribute, see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Code layout

```
scripts/
  sbx                 Entry point. Splits subcommands with argparse
  sbxlib/
    oci.py            Runtime calls: detect, create, exec, start/stop_proxy, copy_out, destroy, gc
    plan.py           plan.json validation, risky items, allowed domain calculation, unverified decision
    runner.py         Run order, step execution, expect evaluation, logging, capture call
    report.py         Verdict calculation, report.json and usage.md generation
images/
  base-node/ base-python/   Sandbox base images
  proxy/                    tinyproxy + allowlist generation script
  capture/                  Playwright image + shoot.py + terminal.html + presets.json
profiles/                   Network allowlists (one host per line)
tests/
  test_units.py             Unit tests that run without a runtime
  e2e_cowsay.json           End-to-end test plan (expected verdict verified)
  e2e_python.json           Python (base-python) end-to-end test (expected verdict verified)
  e2e_isolation.json        Isolation test plan (expected verdict failed)
  e2e_run_allowlist.json    Run phase allowlist test (expected verdict verified, --allow-run-hosts)
  e2e_web.json              Web UI capture: log in to an Express example (expected verdict verified)
  e2e_open_mode.json        open mode reaches public hosts only (expected verdict verified, --allow-open)
  e2e_disk_limit.json       /work limits: endless writer stopped, 8GB file refused (expected verdict partial)
  e2e_claude_skill.json     Claude skill via Claude Code in the sandbox (needs a subscription token)
examples/                   Real evaluation result folders
docs/skill-examples.md      Skill conversation examples
SKILL.md                    Claude skill procedure
```

Principles:

- Python standard library only. The host needs only Python and a container runtime.
- The runtime is always called with an argument list (`subprocess.run([bin, …])`). No shell strings are built.
- Plan commands run with `sh -c` only inside the sandbox.
- Verdict calculation (`report.verdict`) and file checks (`oci.safe_extract`) are pure functions, so they are tested without a runtime.

## Run flow (`runner.run`)

```
validate ─▶ check approval flags ─▶ if unverified, write the report only and stop
   │
   ▼
select backend ─▶ prepare images ─▶ create (2 networks, volume, sandbox)
   │
   ▼  try
start_proxy(install allowed domains, "*" if open) ─▶ _fetch ─▶ install steps ─▶ stop_proxy
   │                                                                             │
   │                  if run.mode == allowlist, start_proxy(run allowed domains); if open, start_proxy("*")
   ▼
run steps (tty) ─▶ capture (capture container, no network) ─▶ copy_out
   │
   ▼  finally
stop_proxy ─▶ destroy ─▶ check leftovers ─▶ write run.json ─▶ report.build
```

## Tests

```sh
# Unit tests (no runtime needed, under 1 second)
python3 -m unittest discover tests -v

# End-to-end test: should give verified and 0 leftover resources
scripts/sbx run tests/e2e_cowsay.json --out /tmp/e2e
podman ps -a --filter label=sbx=1        # should be empty

# Python (base-python) end-to-end test: verified
scripts/sbx run tests/e2e_python.json --out /tmp/e2e-py

# Isolation test: all 4 demo steps fail, verdict should be failed
scripts/sbx run tests/e2e_isolation.json --out /tmp/iso

# Run phase allowlist: only allowed domains pass, verdict should be verified
scripts/sbx run tests/e2e_run_allowlist.json --out /tmp/runallow --allow-run-hosts

# Compare runtimes
scripts/sbx run tests/e2e_cowsay.json --out /tmp/e2e-docker --backend docker

# Web UI capture: verified, screenshots of the login page before and after logging in
scripts/sbx run tests/e2e_web.json --out /tmp/web
```

What the unit tests cover:

| Target | Tests |
| --- | --- |
| Plan validation | Valid plan, 5 kinds of field errors, duplicate id, number of `run` steps, wildcard domain rejected |
| Risky items | Install and run `open`, `extra_hosts`, `curl \| sudo bash`, `bash <(wget …)` |
| Run phase allowlist | Merging profiles and domains, repository host excluded; no domains, domains given with `none`, and wildcards are errors |
| Verdict | The five branches + whether a step whose record is missing after an abort blocks `verified` |
| `usage.md` | ```` ``` ```` in output does not break the code block, failed commands are not in the body |
| `copy_out` | Rejects symbolic links, `../`, disallowed extensions, fake PNGs, oversized files; stops a stream past the size limit without buffering it |

## Extending

### Add a network profile

Write exact host names in `profiles/<name>.txt`, one per line. Lines starting with `#` are ignored.

```
# profiles/crates.txt
crates.io
index.crates.io
static.crates.io
```

Use it in a plan as `"profiles": ["crates"]`. Wildcards are not supported. Find the needed domains in `logs/proxy.log` of a failed run.

### Add a base image

Create `images/base-<name>/Containerfile` and it can be used right away in a plan's `sandbox.image`. Requirements:

```dockerfile
FROM docker.io/library/golang:1.23-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -u 10001 -m -d /home/sbx sbx \
 && mkdir /work && chown 10001:10001 /work      # an empty volume inherits this ownership
ENV GOPATH=/work/.global GOFLAGS=-modcacherw     # so installed binaries go to /work/.global/bin
USER 10001
WORKDIR /work
```

- There must be a uid 10001 user and a `/work` owned by 10001.
- `git`, `sh`, `timeout` (coreutils), `tar`, `du` and `stty` must be present. Debian-based images include them by default.
- Set environment variables so global installs land in `/work/.global/bin`. The runner puts this path at the front of `PATH`.
- Add a matching network profile as well.

### Add a capture preset (planned for v0.2)

Add an entry to `images/capture/presets.json`, and change the preset check in `plan.py` (`{"raw"}`) and `"preset": "raw"` in `runner.capture` together.

```json
"card": { "width": 1080, "height": 1350, "scale": 2, "cols": 48, "maxRows": 28, "fontSize": 18 }
```

For a narrow preset like `card`, the run phase `stty cols` must be set to the same width so line wrapping matches. Right now it is fixed by `size=(100, 30)` in `oci.Sandbox.exec`.

### Add a runtime driver (KVM, etc.)

There is only one driver now, `oci.Sandbox`, so there is no separate common interface file. When you write a second driver, implement the methods below with the same names and return formats, and make `runner.run` pick the class by backend name.

| Method | Returns |
| --- | --- |
| `ensure_image(tag, ctx)` | Image ID |
| `create(image, memory, cpus, env_file)` | Nothing |
| `exec(cmd, timeout, tty, workdir, container, input)` | `{exit, stdout, stderr, seconds, timeout}` |
| `start_proxy(hosts)` / `stop_proxy()` | Nothing / proxy log string |
| `start_capture(image)` | Nothing |
| `copy_out(container, path, dest)` | `(written files, rejected list)`. Reuses `oci.safe_extract` |
| `destroy()` | List of leftover resources |

### Handle runtime differences

If option differences show up in Docker or nerdctl, branch on `self.bin` in `oci.py`. Known candidates:

- Passing `--network` twice when creating the proxy: reported to be supported by Docker 25 or later, nerdctl and Podman, but confirmed on Podman only.
- Field names in `info --format json`: `_info()` reads Podman (`host`) and the Docker family (`ServerVersion`) separately.

## Plugin packaging

The repository root is both the skill and a Claude Code plugin:

- `.claude-plugin/plugin.json` declares the plugin with `"skills": ["./"]`, so the root `SKILL.md` is the plugin's skill and `scripts/`, `images/`, `profiles/` sit next to it.
- `.claude-plugin/marketplace.json` lists that plugin, so `/plugin marketplace add spro1/sandbox-eval` works.
- `.claude-plugin/icon.png` is the listing icon (1024×1024).

Check both manifests before a release:

```sh
claude plugin validate .
claude plugin validate .claude-plugin/marketplace.json
```

Bump `version` in both manifests and in `CHANGELOG.md` together.

## Known shortcuts

List them with `grep -rn "shortcut:" scripts images`.

There are none at the moment.

---

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · [Plan](plan.md) · [Output](output.md) · [Security](security.md) · [Troubleshooting](troubleshooting.md) · **Development** · [한국어](ko/development.md)</sub>
