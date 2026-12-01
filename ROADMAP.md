# 🗺 Roadmap

<sub>[← README](README.md)</sub>

Status as of v0.1. Each item links to its tracking issue.

## Now (v0.1)

- [x] OCI driver for Podman, nerdctl and Docker (auto-detect, rootless first)
- [x] Allowlist proxy for the install phase; per-phase network modes (`none`, `allowlist`, `open`)
- [x] CLI tools on Node 22 and Python 3.12 base images
- [x] Terminal capture (`raw` preset) and the `report.html` summary page
- [x] Verdicts from `expect` results only; `report.json`, `usage.md`
- [x] Measured on Podman 6.0.1 rootless (macOS arm64); used as a Claude Code skill on real repositories
- [ ] Measure the same plans on Docker and nerdctl — [#1](https://github.com/spro1/sandbox-eval/issues/1)

## Next (v0.2)

- [x] Web UI capture (`capture: browser`) with click/fill/press actions
- [ ] `card` (1080×1350) and `reels` (1080×1920) capture presets — [#2](https://github.com/spro1/sandbox-eval/issues/2)

## Later (v0.3)

- [x] Evaluate Claude skills with Claude Code inside the sandbox on a subscription token (`tests/e2e_claude_skill.json`), with a session screenshot
- [x] Distribute as a Claude Code plugin (`/plugin install sandbox-eval --marketplace spro1/sandbox-eval`)
- [ ] MCP servers and a host-side relay so no token enters the sandbox — [#6](https://github.com/spro1/sandbox-eval/issues/6)
- [ ] Verify gVisor (`runsc`) and Kata runtimes — [#7](https://github.com/spro1/sandbox-eval/issues/7)

## Beyond

- [ ] VM driver (KVM) for tools that need Docker, systemd or kernel modules inside — [#8](https://github.com/spro1/sandbox-eval/issues/8)

## Hardening and cleanup

- [x] Fold long capture output by screen rows
- [ ] Hard disk quota for `/work` — [#3](https://github.com/spro1/sandbox-eval/issues/3)
- [ ] Stream `copy_out` instead of buffering the whole tar — [#4](https://github.com/spro1/sandbox-eval/issues/4)
- [ ] More network profiles and base images (crates, Go) — [#5](https://github.com/spro1/sandbox-eval/issues/5)
- [ ] Public release checklist: Pages, vulnerability reporting, topics, tag — [#9](https://github.com/spro1/sandbox-eval/issues/9)
