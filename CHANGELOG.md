# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Apache-2.0 license.
- Claude Code plugin and marketplace manifests (`.claude-plugin/`), with icon.
- `capture: "browser"`: web UI screenshots with click/fill/press actions and `expect.page_contains` (`tests/e2e_web.json`).
- `capture: "claude"`: Claude session screenshot and transcript from `claude -p` stream-json.
- Evaluating Claude skills with Claude Code inside the sandbox on a subscription token (`claude setup-token`), with only `api.anthropic.com` reachable in the run phase (`tests/e2e_claude_skill.json`, verified with anthropics/skills `internal-comms`).
- `--env-file` values (8+ characters) are redacted as `<redacted:NAME>` in logs, reports and screenshots.
- `sbx gc --images` removes images built from older versions of `images/`.
- Usage guide section "Evaluating Claude skills".

### Security

- `--env-file` secrets reach only run-phase commands (`exec -e NAME`); previously they were set on the container, so install scripts could read them.
- `proxy.log` is redacted; overlapping secrets are redacted longest first.
- Session, message, request and tool-call ids from `capture: "claude"` runs are scrubbed from results.
- `open` mode refuses IP literals, single-label names and internal names, so the host, LAN and cloud metadata addresses stay unreachable.
- At most 2 MB of stdout and stderr is kept per step, so a noisy tool cannot exhaust host memory or disk.
- `/work`: no single file past 4GB (`--ulimit fsize`), and total usage is checked every 0.5 s while a step runs; past the limit the step is stopped (previously checked only after the step).
- `copy_out` streams the tar and stops past 264 MB instead of reading it all into memory.

### Fixed

- Plans with wrong field types are rejected by `validate` instead of crashing the run.
- Malformed `claude` stream output no longer crashes the run.
- Screenshots and page results from an earlier attempt no longer appear in a new report; attempt numbers no longer repeat.
- A missing runtime still writes a consistent report; capture time scales with the number of screens.

- Terminal capture folds long output by screen rows; the prompt never scrolls off.
- Image tagging ignores caches such as `__pycache__` (previously crashed).

## [0.1.0] - 2026-12-01

First version.

### Added

- `sbx` runner with `detect`, `validate`, `run`, `report` and `gc` commands; Python standard library only.
- OCI driver for Podman, nerdctl and Docker with automatic selection (rootless first) and `--runtime runsc|kata`.
- Hardened sandbox: non-root user, all capabilities dropped, `no-new-privileges`, read-only root, tmpfs, pids/memory/CPU limits.
- tinyproxy allowlist proxy; network profiles for npm, PyPI and GitHub.
- Per-phase network modes: install `allowlist`/`open`, run `none`/`allowlist`/`open`, each risky mode behind an `--allow-*` flag.
- `plan.json` schema with validation and approval flags for risky items.
- Terminal capture in an isolated Playwright container (xterm.js renderer, `raw` preset).
- Verdicts (`verified`, `partial`, `failed`, `unverified`) computed only from `expect` results.
- Results in `~/sandbox-eval-results/`: `report.html` summary page, `report.json`, `usage.md`, screenshots, logs; `--open` to view.
- Claude Code skill (`SKILL.md`) with approval stop, host-command limits, prompt-injection handling and private-repository refusal.
- Base images for Node 22 and Python 3.12.
- Unit tests and end-to-end plans (Node, Python, isolation, run-phase allowlist); example results.
- English docs with Korean translation, intro page.
