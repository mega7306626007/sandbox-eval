# 🗂 Examples

<sub>[← README](../README.md) · [Skill examples](../docs/skill-examples.md) · [Output and verdicts](../docs/output.md)</sub>

Real result folders (2026-12-01, macOS arm64, Podman 6.0.1 rootless). Open `report.html` in any folder for the summary page; on GitHub, `usage.md` renders directly.

| Folder | Verdict | Summary | How it was run |
| --- | --- | --- | --- |
| [`slugify-cli@9d7cc5e`](slugify-cli@9d7cc5e/usage.md) | 🟢 `verified` | Install and 4 of 4 demo steps passed on the first try | Claude Code skill |
| [`python-tabulate@268615a`](python-tabulate@268615a/usage.md) | 🟢 `verified` | `pip install .` (with build dependencies) on the `base-python` image, 5 of 5 demo steps passed | `tests/e2e_python.json` |
| [`is-up-cli@9c6e391`](is-up-cli@9c6e391/usage.md) | 🔴 `failed` | Installs, but the core feature depends on an external API (`isitup.org`) that did not answer; recorded as failed after 2 attempts | Claude Code skill |
| [`isolation-check@eef317a`](isolation-check@eef317a/usage.md) | 🔴 `failed` by design | Every escape attempt fails: direct internet, proxy after install, writing to `/`, becoming root | `tests/e2e_isolation.json` |

## What to look at

**slugify-cli** — the normal flow. `usage.md` contains only commands that passed and their output.

**python-tabulate** — a Python tool. The version (`0.10.1.dev79+g268615a5c`) comes from the git metadata of the commit cloned inside the sandbox, and the console script lands in `/work/.global/bin`.

**is-up-cli** — how failures are recorded.

- Attempt 1: the tool's HTTP library (`got`) ignores proxy variables, so `ENOTFOUND`.
- Attempt 2: rerun with `--note`. The proxy connected to `isitup.org:443`, but no answer came within 60 seconds (`timeout`).
- `attempts`, `plan_changes` in `report.json` and `logs/proxy.log` keep the history.
- The session also exposed a planning mistake: the demo was placed in an `install` step, so every later demo was skipped. Since then `SKILL.md` says "install steps install only", and the run-phase `allowlist` mode exists. Today the plan would keep `live-check` in the run phase and open only `isitup.org`.
- The full conversation is in [Skill examples](../docs/skill-examples.md).

**isolation-check** — the result of the isolation test. The install steps prove the allowlist works (allowed registry reachable, other hosts refused with 403). The four run steps are escape attempts that are expected to fail, so `failed` is the correct outcome here.

The slugify-cli and is-up-cli sessions ran in Korean, so the captions in their `plan.json` (and on their summary pages) are Korean.

## Reproduce

```
> Try https://github.com/sindresorhus/slugify-cli in a sandbox and verify it works
```

Or run a folder's `plan.json` directly:

```sh
scripts/sbx run examples/slugify-cli@9d7cc5e/plan.json --open
```
