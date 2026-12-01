# 🩺 Troubleshooting

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · [Plan](plan.md) · [Output](output.md) · [Security](security.md) · **Troubleshooting** · [Development](development.md) · [한국어](ko/troubleshooting.md)</sub>

When something fails, first look at "Output of failed steps" in `report.html`. For more detail, look in two places.

```sh
# Reasons and output tail of failed steps
cd ~/sandbox-eval-results/<folder>
python3 -c "
import json
for l in open('logs/steps.jsonl'):
    r = json.loads(l)
    if r['status'] != 'pass':
        print('#', r['attempt'], r['id'], r['reasons']); print((r['stdout'] + r['stderr'])[-1500:])"

# Domains blocked by the proxy
grep -i filtered logs/proxy.log
```

## Runner

| Symptom | Cause | Fix |
| --- | --- | --- |
| `no usable container runtime (requested: auto)` | The runtime is not running | `podman machine start` or start Docker Desktop, then `sbx detect` |
| `approval required: …  -> --allow-…` | The plan has a risky item | Review it and add the matching flag |
| `error: sandbox.image must be one of …` | Image name does not exist | `base-node` or `base-python` |
| Stuck for a long time at `building image: …` | First run. The capture image is 2.5GB | Wait. On a slow network it can take 10 minutes or more |
| `podman build --platform failed: …` | Could not reach the image registry | Check the host network and run again. Built images are reused |
| `proxy did not start: …` | The runtime does not support attaching two networks at once | Please open an issue with the `error` from `report.json` (expected below Docker 25) |
| `leftover resources: […] -> sbx gc` | Runtime error during deletion | `scripts/sbx gc` |

## Fetch step (`_fetch`)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `could not fetch the repository, or the commit differs` | The commit is not in the default branch history (another branch or a fork) | Check the commit again with `git ls-remote <url>`. Use the full 40 characters |
| Same error, short commit | The 7-character prefix matches several commits | Switch to 40 characters |
| Private repository | Credentials are not passed in | Not supported (by design) |

## Install phase

| Output | Cause | Fix |
| --- | --- | --- |
| `403 Filtered`, `ECONNREFUSED`, `getaddrinfo ENOTFOUND <domain>` | Domain not on the allowlist | Find the domain in `proxy.log` → add a profile (`github`, etc.) or `extra_hosts` + `--allow-extra-hosts` |
| `sh: 1: rollup: not found` or another missing build tool in `npm install -g .` | The `prepare` script uses dev dependencies | `npm install && npm install -g .` |
| `EACCES`, `Permission denied` (global install) | Trying to write to a system path | `npm install -g` and `pip install` are set up to go to `/work/.global`. Remove `sudo`, `--prefix /usr/local` and the like |
| `Read-only file system` | Trying to write to `/`, `/usr`, etc. | Only `/work`, `/tmp` and `/home/sbx` are writable. Look for an option that changes the install path |
| `apt-get: … Permission denied` | System packages are needed | Not supported. Add a base image that has the needed libraries ([Development guide](development.md#add-a-base-image)) |
| `wget: bad address` or `ENOTFOUND <domain>` but nothing in `proxy.log` | busybox `wget` or an HTTP library that ignores the proxy (Node `got`, etc.). Node's built-in `fetch` and `http` follow the proxy with `NODE_USE_ENV_PROXY=1` | A problem with the tool. Find another install method or record it as `failed` |
| `Killed`, exit code 137, status `fail` | Memory limit exceeded | Raise `limits.memory`. The cap is half the runtime VM memory, so check the VM memory too |
| Status `timeout` | Step timeout exceeded | Raise `timeout` (`15m` or more for native builds) |
| `/work usage exceeded 4096MB (N MB), step stopped` | The step wrote more than 4GB under `/work` (dependencies, build output, data) | The limit is fixed (`WORK_LIMIT_MB` in `runner.py`). Install fewer extras, or clean build caches in the same step |
| `File size limit exceeded`, `EFBIG` | One file reached 4GB | Same limit, enforced per file by the kernel |
| `node-gyp` error, `gcc: not found` | No build tools for native modules | The base images have no build tools. Use a version with prebuilt binaries or add an image |

## Run phase

| Symptom | Cause | Fix |
| --- | --- | --- |
| `command not found` | The executable has a different name, or it was installed outside `PATH` | Check `bin` in `package.json` or `scripts` in `pyproject.toml`. Add `ls /work/.global/bin` to the install phase to check |
| `output does not contain '…'` but it shows on screen | The string is split by color codes, or the case differs | Color codes are removed before comparing. Use a shorter key word |
| `ENOTFOUND`, `ENETUNREACH` | Network is needed while running | Fetch it in the install phase, or open only that domain with `run.mode: allowlist` + `extra_hosts` and `--allow-run-hosts`. If you cannot name the domains, `open` + `--allow-open` |
| Output line wrapping looks odd | Terminal width is fixed at 100 columns | Expected. Screenshots also use 100 columns |
| `file … not found` | A relative `file_exists` path is resolved from `/work/src` | Check the path. If it was created in `/tmp`, use an absolute path |
| `timeout` while waiting for interactive input | There is no standard input | Use a non-interactive option such as `--yes` or `-y`, or `printf 'y\n' \| command` |

## Capture

A failed capture does not change the verdict. Look at `capture_error` in `report.json`.

| Symptom | Cause | Fix |
| --- | --- | --- |
| `No module named 'playwright'` | The capture image is outdated | Check that `images/capture/Containerfile` is current. It is rebuilt automatically when its content changes |
| Chromium launch error | Out of memory | Raise the runtime VM memory (capture container limit is 2GB) |
| `… N bytes of output dropped (limit 2097152) …` | The step printed more than 2 MB to stdout or stderr | Expected safety limit. Make the command quieter, or redirect bulk output to a file and check it with `file_exists` |
| A line ends with `…` | Lines longer than 3 screen rows are clipped so the screen stays readable | Expected. The full output is in `logs/steps.jsonl` |
| `port N did not open` | The server failed to start, listens on another port, or binds only a different interface | Check the log tail in the step output; make it listen on `0.0.0.0` or `127.0.0.1` at `browser.port` |
| `no page contains '…'` | The text is not in the page's visible text, or an action did not do what was expected | Look at the page screenshots; add `wait_for` for content that loads later |
| `TimeoutError` in a page result | A `wait_for` selector or an action target never appeared | Check the selector against the screenshot |
| Web page looks unstyled | The page loads CSS or fonts from the internet, which the run phase blocks | Expected with `run.mode: none`; allow those hosts with `run.mode: allowlist` if needed |
| Gaps between Korean characters | The terminal draws Korean characters 2 columns wide | Expected |

## If it still does not work

> [!TIP]
> The verdict is the result. A `failed` or `partial` is still a useful record of "this is what happened when we tried it in this environment". Retries are limited to 2, and failure reasons are kept under "Not verified" in `usage.md`.

---

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · [Plan](plan.md) · [Output](output.md) · [Security](security.md) · **Troubleshooting** · [Development](development.md) · [한국어](ko/troubleshooting.md)</sub>
