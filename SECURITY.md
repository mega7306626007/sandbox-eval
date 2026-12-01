# 🔒 Security policy

<sub>[← README](README.md) · [Security model](docs/security.md)</sub>

sandbox-eval runs code from repositories that may be malicious. Reports about the isolation itself are the most valuable kind of contribution.

## What counts as a security issue

- Code inside the sandbox reads or writes host files, or escapes the container.
- The sandbox reaches the network when the plan says it should not (for example in `run.mode: none`), or reaches hosts outside the allowlist.
- Something written into the results folder is not a regular file with an allowed extension, or lands outside that folder.
- Tool output is interpreted as HTML or script in `report.html`, or as instructions by the skill.
- Host environment variables, credentials or keys reach the sandbox without `--env-file` and `--allow-secrets`.

Known limits are listed in the [security model](docs/security.md#known-limits) (shared kernel with runc/crun, allowlisted registries can still serve malicious packages, `/work` disk quota is checked after each step). Reports that improve on these are welcome as normal issues.

## How to report

Please use GitHub's **private vulnerability reporting** for this repository (Security tab → "Report a vulnerability"). Include:

- the runtime, version and OS (`scripts/sbx detect` output),
- a minimal `plan.json` that reproduces it,
- what happened and what you expected.

Please do not open a public issue or pull request for these until a fix is released. We aim to acknowledge reports within 7 days.

## Supported versions

Only the latest release receives fixes.
