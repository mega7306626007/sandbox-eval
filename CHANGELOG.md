# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.1.0] - 2026-12-01

First public release.

### Added

- `sbx` runner with `detect`, `validate`, `run`, `report` and `gc [--images]` commands; Python standard library only.
- OCI driver for Podman, nerdctl and Docker with automatic selection (rootless first) and `--runtime runsc|kata`.
- Claude Code plugin and marketplace (`/plugin install sandbox-eval --marketplace spro1/sandbox-eval`); the skill (`SKILL.md`) waits for approval, limits host commands, reports instructions planted for agents and refuses private repositories.
- `plan.json` with validation (including field types) and approval flags for risky items.
- Verdicts (`verified`, `partial`, `failed`, `unverified`) computed only from `expect` results.
- Captures: terminal (folded by screen rows), web UI (`capture: "browser"` with click/fill/press actions and `expect.page_contains`) and Claude sessions (`capture: "claude"`).
- Evaluating Claude skills with Claude Code inside the sandbox on a subscription token (`claude setup-token`).
- Results in `~/sandbox-eval-results/`: `report.html` summary page, `report.json`, `usage.md`, screenshots, logs; `--open` to view.
- Base images for Node 22 and Python 3.12; network profiles for npm, PyPI and GitHub.
- Unit tests and end-to-end plans (Node, Python, web UI, Claude skill, isolation, run-phase allowlist, open mode, disk limits); example results.
- English docs with a Korean translation, intro page, Apache-2.0 license.

### Security

- Sandbox: non-root user, all capabilities dropped, `no-new-privileges`, read-only root, tmpfs, pids/memory/CPU limits, no host mounts.
- Network per phase: install through an allowlist proxy, run phase without network by default; `allowlist` and `open` need `--allow-run-hosts` / `--allow-open`. `open` mode refuses IP literals, single-label and internal names, so the host, LAN and cloud metadata addresses stay unreachable.
- `--env-file` secrets reach only run-phase commands and are redacted from logs (including `proxy.log`), reports and terminal/Claude screenshots. Run ids from Claude sessions are scrubbed.
- Resource limits on output: at most 2 MB of stdout/stderr per step; `/work` limited to 4GB (per-file kernel limit plus a live total check); results copied out as a bounded stream.
- `report.html` escapes all tool output and blocks scripts with a Content Security Policy.
