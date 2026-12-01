# 📝 Writing a plan (`plan.json`)

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · **Plan** · [Output](output.md) · [Security](security.md) · [Troubleshooting](troubleshooting.md) · [Development](development.md) · [한국어](ko/plan.md)</sub>

The runner reads only this file. Claude writes it, and a person can read and edit it before approving, so everything goes in it: what runs, on which network, and what counts as success.

## Overall structure

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source":   { "repo": "…", "commit": "…", "license": "…" },
  "kind": "cli",
  "requires": [],
  "sandbox":  { "backend": "auto", "runtime": "default", "image": "base-node",
                "limits": { "cpus": 2, "memory": "4g", "timeout_total": "20m" } },
  "network":  { "install": { "mode": "allowlist", "profiles": ["npm"], "extra_hosts": [] },
                "run": { "mode": "none" } },
  "steps":    [ … ],
  "capture":  { "presets": ["raw"], "theme": "dark" }
}
```

## Fields

### Top level

| Field | Required | Value | Description |
| --- | --- | --- | --- |
| `schema` | Yes | `sandbox-eval/plan/v1` | Format version |
| `source.repo` | Yes | `https://` URL | Repository to evaluate. URLs with a user name or port are rejected |
| `source.commit` | Yes | 7-40 lowercase hex characters | Checked out after fetching. If the actual HEAD differs, the fetch step fails. **The full 40 characters are recommended** |
| `source.license` | No | String | Recorded in the report as is |
| `kind` | No | `cli` `web` `library` `skill` `mcp-server` | Default `cli`. v0.1 handles every kind with terminal capture |
| `requires` | No | List | See the table below |

### `requires`

| Value | Result |
| --- | --- |
| `docker`, `systemd`, `kernel-module`, `gpu` | Not run; `unverified`. Outside the scope of v0.1 containers |
| `api-key:<NAME>` | `unverified` if `--env-file` does not have that name. Runs if it does (requires `--allow-secrets`) |

`<NAME>` is uppercase letters, digits and underscores, starting with an uppercase letter (`api-key:OPENAI_API_KEY`).

### `sandbox`

| Field | Default | Value | Description |
| --- | --- | --- | --- |
| `backend` | `auto` | `auto` `podman` `nerdctl` `docker` | `--backend` takes precedence |
| `runtime` | `default` | `default` `runsc` `kata` | `--runtime` takes precedence. gVisor or Kata must be installed |
| `image` | Required | `base-node` `base-python` | Name of a folder under `images/` starting with `base-` |
| `limits.cpus` | `2` | Positive number | Number of CPUs |
| `limits.memory` | `4g` | `512m`, `4g` format | Lowered to half of the runtime's memory if it exceeds that |
| `limits.timeout_total` | `20m` | `90s`, `20m`, `1h` | Overall limit. When exceeded, the remaining steps are `skipped` |

Base images:

| Image | Contents | Global install location |
| --- | --- | --- |
| `base-node` | Node 22, npm, git (Debian bookworm) | `npm install -g` → `/work/.global/bin` |
| `base-python` | Python 3.12, pip, git (Debian bookworm) | `pip install` → `/work/.global/bin` (`PIP_USER=1`) |

`/work/.global/bin` is on `PATH`, so installed commands run by name alone. `sudo` and `apt-get install` are not available (non-root, read-only root).

### `network`

| Field | Default | Value | Description |
| --- | --- | --- | --- |
| `install.mode` | `allowlist` | `allowlist` `open` | `open` means a proxy with no filter. Requires `--allow-open` |
| `install.profiles` | `[]` | `npm` `pypi` `github` | Allows the domains in `profiles/<name>.txt` |
| `install.extra_hosts` | `[]` | Exact host names | Domains not in a profile. No wildcards. Requires `--allow-extra-hosts` |
| `run.mode` | `none` | `none` `allowlist` `open` | See the table below |
| `run.profiles` | `[]` | Profile names | Only with `run.mode: allowlist` |
| `run.extra_hosts` | `[]` | Exact host names | Only with `run.mode: allowlist`. No wildcards |

**Network mode per phase**

| Mode | Install phase | Run phase | Approval |
| --- | --- | --- | --- |
| `none` | Not allowed | Default. Cannot connect anywhere | None |
| `allowlist` | Default. Profiles + `extra_hosts` + repository host | Profiles + `extra_hosts` only (repository host is not allowed automatically) | Install: `--allow-extra-hosts` if `extra_hosts` is set / Run: `--allow-run-hosts` |
| `open` | Any public host name (HTTP and port 443); IP literals, `localhost` and internal names refused | Same | `--allow-open` |

In every mode the sandbox does not connect to the outside network directly; it goes through the proxy. Programs that do not support a proxy cannot connect even with `open`.

If an external API is needed during the run phase, try `allowlist` before `open`.

```json
"run": { "mode": "allowlist", "extra_hosts": ["api.example.com"] }
```

The repository host (`github.com` etc.) is allowed automatically. Domains per profile:

| Profile | Domains |
| --- | --- |
| `npm` | `registry.npmjs.org` |
| `pypi` | `pypi.org`, `files.pythonhosted.org` |
| `github` | `github.com`, `codeload.github.com`, `objects.githubusercontent.com`, `raw.githubusercontent.com`, `release-assets.githubusercontent.com` |

The `github` profile is needed when installation fetches other GitHub repositories or release files (git dependencies, binary downloads, etc.).

### `steps[]`

| Field | Required | Value | Description |
| --- | --- | --- | --- |
| `id` | Yes | Lowercase letters, digits and hyphens, at most 40 characters, unique | Used in screenshot file names |
| `phase` | Yes | `install` `run` | `install` uses `network.install` (allowlist by default), `run` uses `network.run` (no network by default) |
| `run` | Yes | Shell command | Runs with `sh -c` in `/work/src` |
| `timeout` | No | `30s`, `5m` | Default 5 minutes. When exceeded, the step is killed and marked `timeout` |
| `expect` | No | Table below | Without it, only exit code 0 is checked |
| `capture` | No | `terminal` `claude` `browser` `none` | Default `none`. Only meaningful for `run` steps. See [Capture types](#capture-types) |
| `browser` | With `capture: browser` | Object | Port and pages to open; see below |
| `caption` | No | One line | Used as the heading in `usage.md` and as the step description in cards |

There must be 1-5 `run` steps. There is no limit on the number of `install` steps.

**`expect`**

| Key | Meaning |
| --- | --- |
| `exit` | The exit code must equal this value (default 0). To demonstrate a failure, set it to `1` etc. |
| `stdout_contains` | The output, with color codes removed, must contain this string |
| `file_exists` | This path must exist after the step ends. Relative paths are based on `/work/src` |
| `page_contains` | Only with `capture: browser`. At least one page's visible text must contain this string |

What `stdout_contains` checks depends on the step. `capture: "terminal"` and `"none"` run steps run in a pseudo-terminal, so standard error is merged in. `install` steps and `capture: "claude"` steps check standard output only. For `capture: "browser"` steps, the output is only the port wait (`listening on N`); check pages with `page_contains` instead. At most 2 MB of each stream is kept.

**Execution environment**

| Item | Value |
| --- | --- |
| Working folder | `/work/src` (the repository, writable) |
| Writable locations | `/work` (volume, 4GB: no single file past 4GB, total watched while steps run), `/tmp` (512MB), `/home/sbx` (1GB) |
| User | `sbx` (uid 10001), host name `sandbox` |
| Terminal (`run` steps) | 100 columns × 30 rows, `TERM=xterm-256color`, `FORCE_COLOR=1` |
| Proxy variables | `HTTP(S)_PROXY`, `http(s)_proxy`, `NODE_USE_ENV_PROXY=1` (Node's built-in `fetch` and `http` also follow the proxy). In a phase with no proxy, even name lookup fails |
| Kept between steps | All files in the three locations above (steps run one after another in the same container) |

### Capture types

| `capture` | What the step does | Screenshot |
| --- | --- | --- |
| `terminal` | Runs the command in a 100×30 pseudo-terminal | The terminal output. Long output is folded by screen rows; the prompt and exit line always stay |
| `claude` | Runs `claude -p … --output-format stream-json --verbose` | The Claude session: model and loaded skills, tool calls, replies, errors, result. `usage.md` gets the same summary |
| `browser` | Starts the command **in the background** and waits until `browser.port` accepts connections | One screenshot per page, taken by a browser in the capture container on the sandbox's internal network |
| `none` | Runs the command | None |

**`browser`**

```json
{ "id": "auth-example", "phase": "run", "run": "node examples/auth/index.js", "capture": "browser",
  "browser": {
    "port": 3000,
    "pages": [
      { "path": "/login", "wait_for": "form" },
      { "path": "/login", "wait_for": "form",
        "actions": [ { "fill": ["#username", "tj"] }, { "fill": ["#password", "foobar"] }, { "click": "input[type=submit]" } ] }
    ]
  },
  "expect": { "page_contains": "Authenticated as tj" } }
```

| Field | Value |
| --- | --- |
| `port` | Port the server listens on inside the sandbox (1-65535). The step passes its first check when the port opens within the step timeout (at most 120 seconds) |
| `pages[]` | 1-5 pages. Each opens fresh at `path` (must start with `/`) |
| `pages[].wait_for` | Optional CSS selector to wait for (10 seconds) |
| `pages[].actions` | Optional, in order: `{"click": sel}`, `{"fill": [sel, text]}`, `{"press": [sel, key]}` |

The step passes when the port opened, every page loaded with HTTP status below 400, and `page_contains` (if set) appears on at least one page. Results per page are in `logs/browser.json`. The server keeps running until the sandbox is removed. Runtime network rules still apply: with `run.mode: none`, the app can reach nothing outside the sandbox.

### `capture`

| Field | Default | Value |
| --- | --- | --- |
| `presets` | `["raw"]` | v0.1 supports only `raw` |
| `theme` | `dark` | `dark` `light` |

## Tips

1. **Install from the manifest.** `package.json` and `pyproject.toml` are more accurate than the install text in the README. Even if the README only shows `curl … | sh`, use the registry package if one exists.
2. **Install from the repository.** To evaluate the pinned commit, `npm install -g .` or `pip install .` is right, not the latest registry release (`npm install -g name`). If you use the registry release, pin the version (`name@1.6.0`).
3. **The first demo is `--help` or `--version`.** You need one step that is hard to fail to tell "installed, but a feature failed" apart.
4. **3-5 demos, each showing one feature.** Each step's `caption` becomes the description on one card.
5. **Create input files inside the step.** Run steps have no network by default, so they cannot download sample files. Create them, as in `printf '# Title\nBody\n' > /tmp/sample.md`, or use samples in the repository.
6. **Write specific `expect` checks.** Checking only the exit code also passes when the tool "did nothing and exited with 0". Also check a key word in the output or a generated file.
7. **Finish everything that needs the network in the install phase.** For tools that download models or data while running, add a command that fetches them in advance in the install phase. If an external API is truly needed while running, open only that domain with `run.mode: allowlist`, and use `open` only when the domain cannot be pinned down. Do not put demos in an `install` step to use the network. If that step fails, all demos are skipped.

## Examples

### Node CLI

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source": { "repo": "https://github.com/piuccio/cowsay", "commit": "eef317a302d025e3f31787566727c49eaee43648", "license": "MIT" },
  "kind": "cli",
  "sandbox": { "image": "base-node", "limits": { "cpus": 2, "memory": "2g", "timeout_total": "15m" } },
  "network": { "install": { "mode": "allowlist", "profiles": ["npm", "github"] }, "run": { "mode": "none" } },
  "steps": [
    { "id": "install", "phase": "install", "run": "npm install --no-audit --no-fund && npm install -g .", "timeout": "5m" },
    { "id": "hello", "phase": "run", "run": "cowsay hello", "capture": "terminal",
      "caption": "Basic use: make the cow talk", "expect": { "exit": 0, "stdout_contains": "hello" } },
    { "id": "dragon", "phase": "run", "run": "cowsay -f dragon 샌드박스에서 실행 중", "capture": "terminal",
      "caption": "Switch characters with -f", "expect": { "exit": 0, "stdout_contains": "샌드박스" } }
  ],
  "capture": { "presets": ["raw"], "theme": "dark" }
}
```

### Python CLI

Part of `tests/e2e_python.json`. Confirmed `verified` on Podman (`examples/python-tabulate@268615a`).

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source": { "repo": "https://github.com/astanin/python-tabulate", "commit": "268615a5c27dc40e5c22454c07b44d5c50410da0", "license": "MIT" },
  "kind": "cli",
  "sandbox": { "image": "base-python", "limits": { "cpus": 2, "memory": "2g", "timeout_total": "15m" } },
  "network": { "install": { "mode": "allowlist", "profiles": ["pypi"] }, "run": { "mode": "none" } },
  "steps": [
    { "id": "install", "phase": "install", "run": "pip install --no-cache-dir --no-warn-script-location .", "timeout": "10m" },
    { "id": "help", "phase": "run", "run": "tabulate --help", "capture": "terminal",
      "caption": "Help", "expect": { "exit": 0, "stdout_contains": "Usage: tabulate" } },
    { "id": "csv-markdown", "phase": "run", "capture": "terminal",
      "run": "printf 'lang,stars\\nPython,3\\nRust,2\\n' | tabulate -r csv -1 -f github",
      "caption": "CSV to a Markdown table", "expect": { "exit": 0, "stdout_contains": "| Python" } },
    { "id": "html-file", "phase": "run", "capture": "terminal",
      "run": "printf 'a b\\n1 2\\n' | tabulate -1 -f html -o table.html && cat table.html",
      "caption": "Save an HTML file with -o", "expect": { "exit": 0, "file_exists": "table.html", "stdout_contains": "<table>" } }
  ]
}
```

- `pip install .` also fetches build dependencies (`flit_scm` for this repository) from PyPI, so the `pypi` profile is needed. The version comes from the git information of the repository fetched into the sandbox (`0.10.1.dev79+g268615a5c`).
- `PIP_USER=1` and `PYTHONUSERBASE=/work/.global` are the defaults, so commands are installed in `/work/.global/bin` and run by name alone.
- Input data is created inside the step with `printf … |`.

> [!TIP]
> Inside a JSON string, write `\n` as `\\n` so that the shell receives `\n`.

### A tool that cannot be run

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source": { "repo": "https://github.com/<owner>/<gpu-tool>", "commit": "<40 characters>" },
  "requires": ["gpu"],
  "sandbox": { "image": "base-python" },
  "steps": [ { "id": "help", "phase": "run", "run": "tool --help" } ]
}
```

Only an `unverified` report is produced, without running anything. In cards, present it only as "according to the official docs".

## Risky items and approval flags

`sbx validate` shows the items below as warnings, not errors. `sbx run` proceeds only with the matching flag.

| Warning | Condition | Flag |
| --- | --- | --- |
| `allow all outbound HTTP(S) in the install phase` / `… in the run phase` | `network.install.mode` or `network.run.mode` is `open` | `--allow-open` |
| `allow outbound access in the run phase: <names>` | `network.run.mode` is `allowlist` | `--allow-run-hosts` |
| `steps[<id>]: pipes a remote script into a shell (<command>)` | `run` has the form `curl … \| sh`, `wget … \| bash`, `bash <(curl …)` | `--allow-pipe-install` |
| `inject real keys: <names>` | `--env-file` is used (shown by `sbx run`, not `sbx validate`) | `--allow-secrets` |
| `allow hosts outside profiles: <hosts>` | `install.extra_hosts` is used | `--allow-extra-hosts` |

---

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · **Plan** · [Output](output.md) · [Security](security.md) · [Troubleshooting](troubleshooting.md) · [Development](development.md) · [한국어](ko/plan.md)</sub>
