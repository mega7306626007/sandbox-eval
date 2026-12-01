# 🗺 Roadmap

<sub>[← README](README.md) · [Issues](https://github.com/spro1/sandbox-eval/issues) · [Milestones](https://github.com/spro1/sandbox-eval/milestones)</sub>

## Released in 0.1.0

- OCI driver for Podman, nerdctl and Docker (auto-detect, rootless first)
- Per-phase network modes (`none`, `allowlist`, `open`) behind an allowlist proxy
- CLI tools on Node 22 and Python 3.12 base images
- Captures: terminal, web UI (`capture: browser`), Claude sessions (`capture: claude`); `report.html` summary page
- Evaluating Claude skills with Claude Code inside the sandbox on a subscription token
- Verdicts from `expect` results only; `report.json`, `usage.md`
- Hardening: secrets only in the run phase, output and `/work` limits, streamed result copy, open-mode filter
- Claude Code plugin (`/plugin install sandbox-eval --marketplace spro1/sandbox-eval`)
- Measured on Podman 6.0.1 rootless (macOS arm64)

See [CHANGELOG.md](CHANGELOG.md) for details.

## Next (0.2)

- [ ] Measure every end-to-end plan on Docker and nerdctl — [#1](https://github.com/spro1/sandbox-eval/issues/1)
- [ ] More network profiles and base images (crates, Go) — [#5](https://github.com/spro1/sandbox-eval/issues/5)
- [ ] Verify the agent-instruction notice rule with a public fixture — [#9](https://github.com/spro1/sandbox-eval/issues/9)

## Later (0.3)

- [ ] MCP servers and a host-side relay so no token enters the sandbox — [#6](https://github.com/spro1/sandbox-eval/issues/6)
- [ ] Verify gVisor (`runsc`) and Kata runtimes — [#7](https://github.com/spro1/sandbox-eval/issues/7)

## Beyond

- [ ] VM driver (KVM) for tools that need Docker, systemd or kernel modules inside — [#8](https://github.com/spro1/sandbox-eval/issues/8)

## Not planned

- `card` and `reels` capture presets ([#2](https://github.com/spro1/sandbox-eval/issues/2))
