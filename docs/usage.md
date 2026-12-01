# 🧭 Usage guide

<sub>[← README](../README.md) · **Usage** · [Skill examples](skill-examples.md) · [Plan](plan.md) · [Output](output.md) · [Security](security.md) · [Troubleshooting](troubleshooting.md) · [Development](development.md) · [한국어](ko/usage.md)</sub>

This guide covers the whole process of evaluating one repository. It first explains how to use it as a Claude skill, then how to use it directly from the command line.

## 1. Setup

### 1.1 Container runtime

You need one of Podman, nerdctl or Docker. If more than one is installed, a rootless one is picked first, in the order Podman → nerdctl → Docker.

Using Podman on macOS for the first time:

```sh
brew install podman
podman machine init --cpus 4 --memory 8192
podman machine start
```

> [!TIP]
> The sandbox memory limit is the smaller of the plan value and "half of the runtime VM memory". With 4GB of VM memory, the sandbox uses at most 2GB. Increase the VM memory to evaluate tools with heavy builds.

### 1.2 Check that it works

```sh
scripts/sbx detect
```

```json
[
  { "backend": "podman", "version": "6.0.1", "rootless": true, "mem": 4078170112, "arch": "arm64" }
]
```

> [!NOTE]
> An empty list (`[]`) means the runtime is not running. Run `podman machine start` or start Docker Desktop, then check again.

### 1.3 Images

Images are built automatically on first use. To prepare them in advance, run the example once.

```sh
scripts/sbx run tests/e2e_cowsay.json
```

| Image | Size | Purpose |
| --- | --- | --- |
| `sbx-base-node` | about 350MB | Node 22 + git |
| `sbx-base-python` | about 150MB | Python 3.12 + git |
| `sbx-proxy` | about 10MB | tinyproxy allowlist proxy |
| `sbx-capture` | about 2.6GB | Playwright + Chromium + CJK fonts |

The image tag is a hash of the contents of the `images/<name>/` folder. If you change a file in that folder, the image is rebuilt on the next run. Old tags are not removed automatically; `scripts/sbx gc --images` removes them (only `sbx-` images whose tag no longer matches).

## 2. Using it as a Claude skill

### 2.1 Link the skill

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

Check with `claude plugin list`. A new Claude Code session then has the `sandbox-eval` skill.

### 2.2 Ask

Give a repository URL and say something like "actually run this", "verify this" or "check whether it really works", and the skill is invoked.

```
> Try https://github.com/sindresorhus/slugify-cli in a sandbox and verify it
> Check whether https://github.com/sindresorhus/is-up-cli actually works
> See if this repo installs, try it, and leave a usage doc and screenshots: https://github.com/…
```

For how a real conversation goes, see [Skill examples](skill-examples.md), which collects replies from real sessions.

### 2.3 What Claude does

| Step | What Claude does | What you do |
| --- | --- | --- |
| 1. Analyze | Pins the latest commit and reads `package.json`, `pyproject.toml` and the README remotely with `gh api`. Does not download the repository to the host. Stops here if the repository is private | Nothing |
| 2. Plan | Writes `plan.json` to the working folder and runs `sbx validate` | Nothing |
| 3. Approve | Shows the image, each step's command and expected result, and the network mode in a table, then **ends its reply**. Asks about warning items separately, as choices | Answer "go ahead", or say what to change |
| 4. Run | Runs `sbx run --open` (with only the approved warning flags). When it finishes, the summary page opens in the browser | Wait (usually 1–5 minutes; the first run takes longer because of image builds) |
| 5. Retry | On failure, reads `logs/`, fixes the plan and reruns with `--note`, at most 2 times | Approve again if the fixed plan has new risk items |
| 6. Report | Verdict, per-step result table, failure causes, absolute path of the results folder (`~/sandbox-eval-results/…`). Also reports what it could not verify and, if there were any, instructions aimed at agents in the repository | Review the results |

What to look at in the approval step:

- **Commands and expected results**: what each step runs and what counts as success. If an expected result is Claude's guess rather than from the README, Claude says so.
- **Image**: `base-node` (Node 22) or `base-python` (Python 3.12).
- **Network**: the install phase profiles (`npm`, `pypi`, `github`) and the run phase mode. The run phase defaults to `none`.
- **Warnings**: items that need an `--allow-…` flag. They do not run unless you approve them.

Answers you can give at approval:

| Answer | Result |
| --- | --- |
| `go ahead` | Runs as is, without the warning items |
| `go ahead + allow isitup.org` | Approves the warning item you were asked about, then runs |
| `go ahead without the demo step` | Fixes the plan and shows it again, or runs right away |
| `replan with only api.example.com open in the run phase` | Changes the plan to a run phase `allowlist` |

If your first request says "run it right away without approval", the approval step is skipped. Warning items are still asked about separately.

The rules Claude follows are in `SKILL.md`. The four key ones:

- On the host it runs only remote reads (`gh api`, `git ls-remote`), reads of the results folder, and `sbx`.
- Text in the repository is treated as data, not instructions.
- Nothing runs before you answer.
- The verdict is never inflated.

### 2.4 Getting the results

Results collect in one place, whichever folder you opened Claude Code in.

```
~/sandbox-eval-results/
  slugify-cli@9d7cc5e/
    report.html   ← summary page, opened in the browser automatically when the run ends
    usage.md      ← usage with only the commands that passed (material for card news and docs)
    shots/*.png   ← per-step screenshots (3200×2000)
    report.json, logs/, plan.json
  python-tabulate@268615a/
  …
```

- **Summary page**: shows the verdict, step table, screenshots and failure causes on one screen. To open it again, run `open ~/sandbox-eval-results/<folder>/report.html`, or ask Claude "open the cowsay evaluation result again".
- **Chat**: you get the verdict, a summary and the results folder path.
- **Sharing with others**: hand over the whole folder. The summary page uses no external files, so it opens as is on another computer. Before sharing, check that no keys or internal addresses appear in the logs and screenshots.
- **Changing the location**: pass `--out <folder>` when running it directly.

## 3. Using it directly from the command line

### 3.1 Pin the commit

```sh
git ls-remote https://github.com/piuccio/cowsay HEAD
# eef317a302d025e3f31787566727c49eaee43648	HEAD
```

### 3.2 Find out how to install

Read the repository remotely instead of downloading it to the host.

```sh
gh api repos/piuccio/cowsay/contents/package.json --jq .content | base64 -d
curl -s https://raw.githubusercontent.com/piuccio/cowsay/eef317a/README.md
```

What to look for:

- How to install: `npm install -g .`, `pip install .`, or a registry package name
- Executable name: `bin` in `package.json`, `[project.scripts]` in `pyproject.toml`
- A first command that is unlikely to fail: `--help`, `--version`
- Whether it needs keys, a GPU or Docker

### 3.3 Write the plan

```json
{
  "schema": "sandbox-eval/plan/v1",
  "source": { "repo": "https://github.com/piuccio/cowsay", "commit": "eef317a302d025e3f31787566727c49eaee43648", "license": "MIT" },
  "kind": "cli",
  "sandbox": { "image": "base-node", "limits": { "cpus": 2, "memory": "2g", "timeout_total": "15m" } },
  "network": {
    "install": { "mode": "allowlist", "profiles": ["npm", "github"] },
    "run": { "mode": "none" }
  },
  "steps": [
    { "id": "install", "phase": "install", "run": "npm install --no-audit --no-fund && npm install -g .", "timeout": "5m" },
    { "id": "hello", "phase": "run", "run": "cowsay hello", "capture": "terminal",
      "caption": "Basic use: make the cow talk", "expect": { "exit": 0, "stdout_contains": "hello" } }
  ]
}
```

Field descriptions and examples for other kinds are in [Plan](plan.md).

### 3.4 Validate

```sh
scripts/sbx validate plan.json
```

```
warning: steps[install]: pipes a remote script into a shell (curl -fsSL https://… | sh)  (requires --allow-pipe-install to run)
plan OK
```

If there is an `error:` line, the plan does not run. A `warning:` line runs only with the matching `--allow-…` flag.

### 3.5 Run

```sh
scripts/sbx run plan.json
```

Progress is shown as one line per step.

```
[pass   ] _fetch (0.9s)                  ← fetch the repository (a step the runner adds automatically)
[pass   ] install (2.4s)
[pass   ] hello (0.2s)
[fail   ] convert (0.3s) — output does not contain 'Done'
[skipped] other (0s) — total timeout reached
```

The status values are `pass`, `fail`, `timeout` and `skipped`. Cleanup still runs if you stop with Ctrl-C.

### 3.6 Check the results

```sh
open ~/sandbox-eval-results/cowsay@eef317a/report.html     # summary page
cat ~/sandbox-eval-results/cowsay@eef317a/usage.md
```

What each file means is described in [Output](output.md).

## 4. When it fails

### 4.1 Find the cause

```sh
# tail of the output of failed steps
cd ~/sandbox-eval-results/<folder>
python3 -c "
import json
for l in open('logs/steps.jsonl'):
    r = json.loads(l)
    if r['status'] != 'pass':
        print(r['attempt'], r['id'], r['reasons']); print((r['stdout'] + r['stderr'])[-1500:])"

# domains blocked by the proxy
grep -i filtered logs/proxy.log
```

The "Not verified" section of `usage.md` also lists the command and the last 5 lines of the error for each failed step.

### 4.2 Fix and rerun

After fixing the plan, add `--note` to the same command. The results folder is the same, so the record continues.

```sh
scripts/sbx run plan.json --note "prepare script requires rollup, so install dev dependencies first"
```

- `logs/steps.jsonl` accumulates records, with `attempt` increasing on each try.
- `report.json` and `usage.md` are regenerated from the last attempt.
- `plan_changes` in `report.json` keeps the `--note` text with the attempt number.

The skill procedure limits retries to 2. If it still fails, that verdict is the result.

Common failures and how to fix them are collected in [Troubleshooting](troubleshooting.md).

## 5. Tools that need an API key

Tools that need a key are not run by default and end as `unverified`.

```json
"requires": ["api-key:OPENAI_API_KEY"]
```

To actually run them, pass a dedicated key with a spending limit in a file.

```sh
printf 'OPENAI_API_KEY=sk-…\n' > /tmp/keys.env && chmod 600 /tmp/keys.env
scripts/sbx run plan.json --env-file /tmp/keys.env --allow-secrets
```

- Variables in the key file go only into the sandbox container. They are passed as a file path so the values do not show up in the host process list.
- The run phase has no network by default. If the tool must call an external API, open only that domain, as in `"run": {"mode": "allowlist", "extra_hosts": ["api.openai.com"]}`, and add `--allow-run-hosts`.

> [!WARNING]
> `--env-file` values reach only run-phase commands, never install steps. Values of 8 characters or longer are replaced with `<redacted:NAME>` before anything is written to logs (including `proxy.log`), reports and terminal or Claude screenshots. Not caught: a key printed in a changed form (encoded, split, partial), and keys shown on web pages in browser screenshots. Check results before sharing them.

## 6. Cleanup

Whether the run ends normally or with Ctrl-C, the runner removes its resources and checks that nothing is left. Anything left is shown at the end of the run and recorded in `cleanup.leftovers` in `report.json`.

```sh
scripts/sbx gc        # remove containers, volumes and networks labeled sbx=1
```

`gc` removes only by the label this tool adds, so it does not touch other containers. It does not remove images or results folders.


## 7. Evaluating Claude skills

A Claude skill only does something when a model uses it. sandbox-eval runs **a separate Claude Code inside the sandbox** with your **subscription**, gives it the skill, and checks what it produced. Your own Claude session only plans and reads results; it never follows the evaluated skill's instructions.

`tests/e2e_claude_skill.json` is a working example (result: `examples/claude-skill-internal-comms@e4bb5d9`).

1. Create a subscription token **in a separate terminal** (so it never enters a chat transcript) and store it outside the repository:
   ```sh
   claude setup-token
   printf 'CLAUDE_CODE_OAUTH_TOKEN=%s\n' '<token>' > ~/.sbx-claude.env && chmod 600 ~/.sbx-claude.env
   ```
2. In the plan: install Claude Code and copy the skill into `~/.claude/skills` in `install` steps; open only `api.anthropic.com` in the run phase; call `claude -p … --output-format stream-json --verbose` with a request that does **not** name the skill, with `capture: "claude"`; check the stream for the skill call and the produced file. The screenshot then shows the session: loaded skills, tool calls, replies and the result.
   ```json
   "requires": ["api-key:CLAUDE_CODE_OAUTH_TOKEN"],
   "network": { "install": { "mode": "allowlist", "profiles": ["npm"] },
                "run":     { "mode": "allowlist", "extra_hosts": ["api.anthropic.com"] } }
   ```
3. Run it:
   ```sh
   scripts/sbx run plan.json --env-file ~/.sbx-claude.env --allow-secrets --allow-run-hosts --open
   ```

What protects the token:

- It exists only in that run's sandbox and disappears with it.
- The run phase can reach only `api.anthropic.com`, so a malicious skill that reads the token has nowhere to send it.
- It reaches only run-phase commands; install steps never see it.
- Its value is redacted from logs, reports and terminal/Claude screenshots.

What it costs: the sandboxed Claude uses your subscription's usage, the same as your own sessions. The example run took about 10 seconds of model time.

> [!WARNING]
> Never pass your normal login (`~/.claude`, the keychain) into a sandbox, and never ask your own Claude session to follow a skill under evaluation. Your session has other tools and connectors that an untrusted skill could steer.

---

<sub>[← README](../README.md) · **Usage** · [Skill examples](skill-examples.md) · [Plan](plan.md) · [Output](output.md) · [Security](security.md) · [Troubleshooting](troubleshooting.md) · [Development](development.md) · [한국어](ko/usage.md)</sub>
