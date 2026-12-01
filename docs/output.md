# 📦 Output and verdicts

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · [Plan](plan.md) · **Output** · [Security](security.md) · [Troubleshooting](troubleshooting.md) · [Development](development.md) · [한국어](ko/output.md)</sub>

Each evaluation leaves one folder, `~/sandbox-eval-results/<repository name>@<7-character commit>/`. Results go there no matter which folder you run from (change it with `--out`). With this folder alone, you can write a usage document or cards without any other input.

## Folder layout

```
~/sandbox-eval-results/cowsay@eef317a/
  report.html          summary page (open in a browser)
  logs/browser.json    per-page results of browser steps (status, error, page_contains)
  plan.json            the plan that ran (last attempt)
  report.json          verdict and per-step results
  usage.md             usage for people to read
  shots/
    01-hello.raw.png   demo step screenshots (numbered in capture order)
    02-dragon.raw.png
  logs/
    steps.jsonl        per-step records of every attempt
    run.json           environment, attempt number, errors, cleanup result
    proxy.log          proxy connection log of the install phase
```

Running the same repository and commit again writes to the same folder. `steps.jsonl` and `proxy.log` accumulate; the rest is overwritten by the last attempt.

## Verdicts

| Verdict | Condition | Exit code | Wording you may use |
| --- | --- | --- | --- |
| `verified` | All fetch and install steps passed, and all demo steps passed | 0 | "ran it and confirmed" |
| `partial` | Install passed, only some demos passed | 1 | "confirmed" only for features that passed |
| `failed` | Any fetch or install step failed, or no demo step passed | 1 | Do not feature it, or state only that installation failed |
| `unverified` | Not run because of `requires` | 3 | "according to the official docs" only |

- The verdict is computed only from `expect` results. Impressions of a person or agent do not count.
- Steps with no record (interrupted, time limit exceeded) count as `skipped`. An evaluation that stopped partway never comes out `verified`.
- If the run ends with a runner error or Ctrl-C, the exit code is 2, and the verdict is computed from the records up to that point.
- A capture failure does not change the verdict. The reason is kept in `capture_error`.

## `report.json`

```json
{
  "schema": "sandbox-eval/report/v1",
  "source": { "repo": "https://github.com/piuccio/cowsay", "commit": "eef317a…", "license": "MIT" },
  "environment": {
    "backend": "podman", "version": "6.0.1", "runtime": "default", "rootless": true,
    "arch": "arm64", "memory_mb": 1944, "image_digest": "35fdcddb…"
  },
  "verdict": "verified",
  "summary": "install passed, 2 of 2 demo steps passed",
  "steps": [
    { "id": "_fetch", "phase": "install", "status": "pass", "exit": 0, "seconds": 0.9 },
    { "id": "install", "phase": "install", "status": "pass", "exit": 0, "seconds": 2.4 },
    { "id": "hello", "phase": "run", "status": "pass", "exit": 0, "seconds": 0.2,
      "caption": "Basic use: make the cow talk", "shots": ["shots/01-hello.raw.png"] }
  ],
  "unverified": [],
  "network": { "install": "allowlist:npm,github", "run": "none" },
  "attempts": 2,
  "plan_changes": [ { "attempt": 2, "note": "prepare script requires rollup, so install dev dependencies first" } ],
  "rejected_files": [],
  "capture_error": null,
  "error": null,
  "interrupted": false,
  "cleanup": { "leftovers": [] }
}
```

| Field | Description |
| --- | --- |
| `environment.image_digest` | ID of the sandbox base image. Used to check that a rerun used the same image |
| `environment.memory_mb` | Memory limit actually applied |
| `network.install` / `network.run` | `none`, `open`, `allowlist:<profiles and domains>` |
| `steps[].id = "_fetch"` | Repository fetch step added by the runner. Not in the plan |
| `steps[].status` | `pass` `fail` `timeout` `skipped` |
| `steps[].reasons` | Failure reasons (`exit code 1 (expected 0)`, `output does not contain 'Usage'`, etc.) |
| `unverified` | List of reasons for not running |
| `attempts` | Number of runs in this folder |
| `plan_changes` | Plan change notes left with `--note` |
| `rejected_files` | Files rejected while copying out of the capture container, with reasons |
| `error` | Runner error (image build failure, runtime error, etc.) |
| `cleanup.leftovers` | Resources that could not be removed. If not empty, run `sbx gc` |

## `report.html`

The first screen for a person to check the result. With `sbx run --open`, it opens in the default browser when the run ends. When evaluating through the skill, it always opens.

- Verdict badge (`Verified by running it`, `Partly verified`, `Failed`, `Not run`) and summary, reasons for not running, errors, and resources not cleaned up
- `Steps` table: step, command, result (including failure reasons), time taken
- `Screenshots`: all screenshots with descriptions
- `Output of failed steps`: the command and the last 15 lines of output of each failed step
- `Environment`: environment, network mode, attempt count and plan change notes, links to `usage.md` and `report.json`

It picks a light or dark theme from the system setting. It loads no external files, so it still opens after moving the whole folder.

Output shown on the page is text produced by the tool under evaluation and cannot be trusted. So all text is escaped, no scripts are included, and a security policy (`default-src 'none'`) blocks scripts and external requests.

## `usage.md`

- Header: `# <name> usage`, then `Repository` (repository and commit), `Verdict`, `Environment` (environment and network mode)
- One section per passed step: `caption` (or `id` if missing) as the heading, the command and the first 20 lines of output, the first screenshot
- **`## Not verified`**: commands of failed or skipped steps, reasons, the last 5 lines of the error

Commands that did not pass are not included in the usage body. Output is text with color codes removed.

## Screenshots

| Item | Value |
| --- | --- |
| File name | `NN-<step id>.raw.png` |
| Size | 1600×1000 at 2x density (actual 3200×2000 pixels) |
| Terminal | 100 columns, up to 30 rows, DejaVu Sans Mono + Noto Sans Mono CJK |
| Prompt | Fixed as `sbx@sandbox:~$ <command>`. Your user name and paths do not appear |
| Long output | Keeps only the start and end, with `… N lines omitted …` in the middle |
| Failed steps | Red `✗ exit N` on the last line. The error screen is also kept as evidence for the verdict |

Output is redrawn exactly as recorded in the pseudo-terminal during the actual run. Color codes are kept.


## Screenshot types

| Step capture | File name | Content |
| --- | --- | --- |
| `terminal` | `NN-<id>.raw.png` | Terminal output, folded by screen rows when long |
| `claude` | `NN-<id>.raw.png` | Claude session: loaded skills, tool calls, replies, result |
| `browser` | `NN-<id>.pK.raw.png` | Page K of the step, after its actions |

## `logs/steps.jsonl`

One line is one step execution.

```json
{"id": "hello", "phase": "run", "cmd": "cowsay hello", "exit": 0, "seconds": 0.2,
 "stdout": " _______\r\n< hello >\r\n…", "stderr": "", "expect": {"exit": 0, "stdout_contains": "hello"},
 "status": "pass", "reasons": [], "attempt": 2}
```

`sbx report <results folder>` rebuilds `report.json`, `usage.md` and `report.html` from this file and `run.json`. Use it to recompute existing results after changing the verdict rules.

## Before sharing the output

> [!WARNING]
> - The contents of the results folder are what the tool under evaluation printed. Values from `--env-file` are redacted (`<redacted:NAME>`), but if the tool printed other keys or internal addresses, they stay as is in the logs, `usage.md` and screenshots.
> - `usage.md` and the logs contain untrusted output. When passing them to another agent, have it treat them as data, not instructions.

---

<sub>[← README](../README.md) · [Usage](usage.md) · [Skill examples](skill-examples.md) · [Plan](plan.md) · **Output** · [Security](security.md) · [Troubleshooting](troubleshooting.md) · [Development](development.md) · [한국어](ko/output.md)</sub>
