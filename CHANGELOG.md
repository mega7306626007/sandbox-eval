# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Apache-2.0 license.
- `--env-file` values (8+ characters) are redacted as `<redacted:NAME>` in logs, reports and screenshots.
- `tests/e2e_claude_skill.json`: evaluate a Claude skill with Claude Code running inside the sandbox on a subscription token (`claude setup-token`), with only `api.anthropic.com` reachable in the run phase. Verified with anthropics/skills `internal-comms` (`examples/claude-skill-internal-comms@e4bb5d9`).
- Usage guide section "Evaluating Claude skills".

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
