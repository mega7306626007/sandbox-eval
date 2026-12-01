<div align="center">

# 🧪 sandbox-eval

**Run any GitHub repository in a locked-down container on your machine,<br>and keep a verdict, a usage guide and screenshots as proof.**

![version](https://img.shields.io/badge/version-v0.1-blue)
![python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![runtime](https://img.shields.io/badge/runtime-Podman%20%7C%20nerdctl%20%7C%20Docker-892CA0?logo=podman&logoColor=white)
![deps](https://img.shields.io/badge/dependencies-stdlib%20only-success)
![claude](https://img.shields.io/badge/Claude%20Code-skill-D97757)
![license](https://img.shields.io/badge/license-Apache--2.0-blue)

English · [한국어](README.ko.md)

[Quick start](#-quick-start) · [Use it as a Claude skill](#-use-it-as-a-claude-skill) · [Output](#-output) · [How it works](#-how-it-works) · [Docs](#-docs) · [Intro page](https://spro1.github.io/sandbox-eval/)

</div>

<table>
<tr>
<td width="50%"><img src="docs/assets/report-verified.png" alt="Summary page of a verified evaluation"></td>
<td width="50%"><img src="docs/assets/report-isolation.png" alt="Summary page of the isolation test"></td>
</tr>
<tr>
<td align="center"><sub>A passing evaluation · <a href="examples/python-tabulate@268615a">python-tabulate</a></sub></td>
<td align="center"><sub>Isolation test: every escape attempt fails · <a href="examples/isolation-check@eef317a">isolation-check</a></sub></td>
</tr>
</table>

## ✨ What it guarantees

| | |
| --- | --- |
| ✅ **"Verified" means it was actually run** | The verdict is computed only from the expected results written in the plan (`expect`). The usage guide contains only commands that passed. |
| 🔒 **Your machine stays safe, even from a malicious repo** | Non-root user, all capabilities dropped, read-only root filesystem, resource limits. Installs reach only allowlisted hosts; the demo phase has no network by default. |
| 🧹 **Only the results folder is left behind** | The repository is cloned and run inside containers only. Containers, volumes and networks are removed afterwards, and the runner checks that nothing is left. |
| 🙋 **Nothing runs without your approval** | Claude shows the plan and stops. Risky items such as opening the network or `curl \| sh` each need separate approval. |

> [!NOTE]
> This is not a malware scanner and not a benchmark. Its purpose is to give you evidence that you really ran a tool before you write about it.

## 🚀 Quick start

**You need**: Python 3.10+ (standard library only), one container runtime (Podman, nerdctl or Docker), about 3 GB of disk.

```sh
git clone https://github.com/spro1/sandbox-eval.git && cd sandbox-eval

scripts/sbx detect                                  # check the runtime
scripts/sbx run tests/e2e_cowsay.json --open        # sample evaluation (first run builds images)
```

```
[pass   ] _fetch (0.9s)
[pass   ] install (2.4s)
[pass   ] hello (0.2s)
[pass   ] dragon (0.1s)

verdict: verified
results: /Users/<you>/sandbox-eval-results/cowsay@eef317a
summary: /Users/<you>/sandbox-eval-results/cowsay@eef317a/report.html   ← opens in your browser
```

## 🤖 Use it as a Claude skill

Install it as a Claude Code plugin (Claude Code 2.1.275 or later):

```
/plugin install sandbox-eval --marketplace spro1/sandbox-eval
```

Or in two steps, which also works on older versions and from a shell (`claude plugin …`):

```
/plugin marketplace add spro1/sandbox-eval
/plugin install sandbox-eval@sandbox-eval
```

For development, add your clone as a local marketplace instead; the plugin then reads your working copy directly:

```sh
claude plugin marketplace add "$PWD" && claude plugin install sandbox-eval@sandbox-eval
```

Then just give Claude a repository URL.

```
> Try https://github.com/sindresorhus/slugify-cli in a sandbox and verify it works
```

```mermaid
sequenceDiagram
    actor U as You
    participant C as Claude
    participant S as sbx (sandbox)
    U->>C: repository URL + "verify it"
    C->>C: read manifest and README with gh api<br/>write plan.json · sbx validate
    C-->>U: plan table (commands · expected results · network) + risk questions
    U->>C: "go"
    C->>S: sbx run --open
    S-->>U: report.html opens
    C-->>U: verdict · per-step results · failure causes · results path
```

See [real conversations](docs/skill-examples.md), including risk questions, failure reports and private repositories. Korean requests work too.

**Evaluating Claude skills themselves?** A separate Claude Code runs inside the sandbox on your subscription, uses the skill, and only `api.anthropic.com` is reachable. See [Evaluating Claude skills](docs/usage.md#7-evaluating-claude-skills) and the [example result](examples/claude-skill-internal-comms@e4bb5d9/usage.md).

## 📦 Output

Wherever you run it, results land in one place.

```
~/sandbox-eval-results/cowsay@eef317a/
├── report.html        summary page: verdict · steps · screenshots · failure output
├── usage.md           usage guide with only the commands that passed
├── shots/             screenshots: terminal, web page or Claude session
├── report.json        verdict and per-step results (machine-readable)
├── plan.json          the plan that ran
└── logs/              steps.jsonl · proxy.log · run.json
```

<table>
<tr>
<td width="33%"><img src="examples/express-auth@43fca52/shots/02-long-output.raw.png" alt="Terminal capture"></td>
<td width="33%"><img src="examples/claude-skill-internal-comms@e4bb5d9/shots/02-use-skill.raw.png" alt="Claude session capture"></td>
<td width="33%"><img src="examples/express-auth@43fca52/shots/01-auth-example.p2.raw.png" alt="Web UI capture"></td>
</tr>
<tr>
<td align="center"><sub><b>Terminal</b> · long output folded</sub></td>
<td align="center"><sub><b>Claude session</b> · skill picked and used</sub></td>
<td align="center"><sub><b>Web UI</b> · logged in by a real browser</sub></td>
</tr>
</table>

| Verdict | Condition | Wording you may use |
| --- | --- | --- |
| 🟢 `verified` | install and every demo step passed | "ran it and confirmed" |
| 🟡 `partial` | install passed, some demo steps passed | "confirmed" only for the features that passed |
| 🔴 `failed` | install failed, or every demo step failed | do not feature it, or say only that it failed |
| ⚪ `unverified` | not run (needs an API key, GPU, Docker, …) | "according to the official docs" only |

More in [Output and verdicts](docs/output.md).

## 🔧 How it works

```mermaid
flowchart TB
    host["💻 Host · sbx runner"]
    subgraph zone["Isolated zone · container runtime"]
        box["📦 Sandbox<br/>non-root · read-only · limits"]
        proxy["🚦 Allowlist proxy"]
        cap["📸 Capture<br/>no network, or the internal network only for web apps"]
    end
    reg[("🌐 npm · PyPI · GitHub")]
    out[["📁 ~/sandbox-eval-results"]]
    host -- exec --> box
    box -- "install phase<br/>(run phase: blocked by default)" --> proxy
    proxy -- allowlisted hosts only --> reg
    box -. "recorded output / web pages" .-> cap
    cap -- "tar, checked file by file" --> out
```

1. Start the sandbox on an internal network with no route out, and clone the repository at the commit pinned in the plan.
2. Run `install` steps through the allowlist proxy.
3. Remove the proxy and run `run` steps in a pseudo-terminal. If the tool needs an external API, you can open just that host.
4. A capture container renders terminal output and Claude sessions with no network at all; for web apps it joins only the sandbox's internal network, opens the pages, clicks and types as the plan says, and takes screenshots.
5. Compute the verdict, remove every resource, and open the summary page.

**Network modes**

| | `none` | `allowlist` | `open` |
| --- | --- | --- | --- |
| Install phase | — | **default** · profile hosts | everything · `--allow-open` |
| Run phase | **default** · blocked | named hosts only · `--allow-run-hosts` | everything · `--allow-open` |

Threat model and measured results: [Security model](docs/security.md).

## 🛠 Commands

| Command | What it does |
| --- | --- |
| `sbx detect` | available runtimes, versions, rootless status |
| `sbx validate plan.json` | check a plan and flag risky items |
| `sbx run plan.json --open` | create → fetch → install → cut network → demo → capture → report → destroy → open summary |
| `sbx report <results folder> --open` | rebuild the report from logs and open it |
| `sbx gc [--images]` | remove leftover `sbx` containers, volumes and networks (and images from older versions) |

<details>
<summary><b>All <code>sbx run</code> options</b></summary>

| Option | Meaning |
| --- | --- |
| `--backend podman\|nerdctl\|docker` | pick a runtime (default: the plan's, else auto; rootless first) |
| `--runtime runsc\|kata` | stronger isolation with gVisor or Kata (must be installed) |
| `--out <folder>` | parent folder for results (default `~/sandbox-eval-results`) |
| `--open` | open `report.html` when done (macOS `open`, Linux `xdg-open`) |
| `--note "<text>"` | what you changed in the plan for this attempt; recorded in the report |
| `--env-file <file>` | inject real API keys (`KEY=VALUE`) |
| `--allow-open` | allow all outbound traffic in the install or run phase |
| `--allow-run-hosts` | allow named hosts in the run phase |
| `--allow-extra-hosts` | allow hosts outside profiles in the install phase |
| `--allow-pipe-install` | allow `curl … \| sh` style installs |
| `--allow-secrets` | allow `--env-file` |

Exit codes: `verified` 0 · `partial`/`failed` 1 · `unverified` 3 · runner error or missing approval 2

</details>

## 📚 Docs

| | Doc | Contents |
| --- | --- | --- |
| 🧭 | [Usage guide](docs/usage.md) | setup, skill install, getting results, running by hand, retries, API keys, evaluating Claude skills |
| 💬 | [Skill examples](docs/skill-examples.md) | four real conversations with Claude and request tips |
| 📝 | [Writing a plan](docs/plan.md) | every `plan.json` field, network modes, Node and Python examples |
| 📦 | [Output and verdicts](docs/output.md) | results folder, `report.html`, `report.json`, verdict rules |
| 🔒 | [Security model](docs/security.md) | threats and controls, network phases, measurements, limits |
| 🩺 | [Troubleshooting](docs/troubleshooting.md) | symptom → cause → fix, by phase |
| 🧑‍💻 | [Development guide](docs/development.md) | code layout, tests, adding images, profiles and runtimes |
| 🗂 | [Examples](examples/README.md) | real result folders |
| 🗺 | [Roadmap](ROADMAP.md) | what is planned next |

## 🤝 Contributing

Bug reports, evaluation results from other runtimes, and new base images or network profiles are welcome. Start with [`good first issue`](https://github.com/spro1/sandbox-eval/labels/good%20first%20issue) or [`help wanted`](https://github.com/spro1/sandbox-eval/labels/help%20wanted), ask in [Discussions](https://github.com/spro1/sandbox-eval/discussions), and read [CONTRIBUTING.md](CONTRIBUTING.md) and the [code of conduct](CODE_OF_CONDUCT.md). To report a sandbox escape or other security issue, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

<details>
<summary><b>Repository layout and tests</b></summary>

```
scripts/sbx            runner entry point (the only command run on the host)
scripts/sbxlib/        runtime driver · plan checks · runner · verdict and reports
images/                sandbox base images · allowlist proxy · capture image
profiles/              network allowlists (npm, pypi, github)
tests/                 unit tests · end-to-end and isolation plans
examples/              real result folders
docs/                  docs · index.html intro page · assets/ · design/ notes · ko/ Korean translation
SKILL.md               Claude skill procedure and hard rules
```

```sh
python3 -m unittest discover tests                                  # unit tests (no runtime needed)
scripts/sbx run tests/e2e_cowsay.json                               # Node end-to-end → verified
scripts/sbx run tests/e2e_python.json                               # Python end-to-end → verified
scripts/sbx run tests/e2e_isolation.json                            # isolation → every escape blocked, failed
scripts/sbx run tests/e2e_run_allowlist.json --allow-run-hosts      # run-phase allowlist → verified
scripts/sbx run tests/e2e_web.json                                  # web UI: log in to an Express app → verified
scripts/sbx run tests/e2e_open_mode.json --allow-open                # open mode: public hosts only → verified
scripts/sbx run tests/e2e_disk_limit.json                           # /work limits: both writers stopped → partial
```

</details>

---

<sub>Tested on macOS arm64 · Podman 6.0.1 rootless · Claude Code 2.1. Licensed under [Apache-2.0](LICENSE).</sub>
