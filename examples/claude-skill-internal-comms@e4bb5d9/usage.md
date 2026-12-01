# skills usage

- Repository: https://github.com/anthropics/skills @ `e4bb5d960d87126ff3b3a8af1a104b7db67560ba`
- Verdict: **verified** — install passed, 3 of 3 demo steps passed
- Environment: podman 6.0.1, runtime default, network install `allowlist:npm` / run `allowlist:api.anthropic.com`

## install-claude-code

```sh
$ npm install -g @anthropic-ai/claude-code --no-audit --no-fund
```


## install-skill

```sh
$ mkdir -p ~/.claude/skills && cp -r skills/internal-comms ~/.claude/skills/ && ls ~/.claude/skills/internal-comms
```


## Claude Code runs inside the sandbox

```sh
$ claude --version
2.1.333 (Claude Code)
```

![claude-version](shots/01-claude-version.raw.png)

## Claude picks the internal-comms skill on its own and writes the update

```sh
$ CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 claude -p 'Write a 3P update for a team that shipped a container sandbox runner this week. Save it to update.md in the current folder.' --allowedTools 'Skill,Read,Write,Glob' --output-format stream-json --verbose > /work/claude.jsonl 2>&1; echo "exit: $?"; grep -o '"skill":"internal-comms"' /work/claude.jsonl | head -1; grep -o '"is_error":[a-z]*' /work/claude.jsonl | tail -1
exit: 0
"skill":"internal-comms"
"is_error":false
```

![use-skill](shots/02-use-skill.raw.png)

## The 3P update it wrote

```sh
$ head -30 update.md
📦 [Team Name] (Nov 24 – Dec 1, 2026)
Progress: Shipped the container sandbox runner to [production/internal users], which runs [workload, e.g. untrusted code/agent tasks] in isolated containers; [X] jobs run so far with [Y]% success and [Z]s median startup.
Plans: [Onboard the first N teams/workloads], [add resource limits/network policy/image caching], and [set up monitoring and alerts] over the next week.
Problems: [Top issue, e.g. cold-start latency of Z s, or gaps in isolation/hardening]; [blocker or staffing need, if any].
```

![result](shots/03-result.raw.png)
