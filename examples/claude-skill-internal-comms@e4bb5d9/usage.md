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

````sh
$ CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 claude -p 'Write a 3P update for a team that shipped a container sandbox runner this week. Save it to update.md in the current folder.' --allowedTools 'Skill,Read,Write,Glob' --output-format stream-json --verbose
[info] model claude-sonnet-5-5 · skills: internal-comms, deep-research, dataviz, update-config, verify, debug, code-review, simplify
[tool] Skill(internal-comms)
[tool] Read(/home/sbx/.claude/skills/internal-comms/examples/3p-updates.md)
[tool] Write(/work/src/update.md)
[assistant] I saved a draft to `/work/src/update.md`, but only the Progress line is real, and the rest is placeholders. You gave me no team name or numbers, and this repo has nothing about the sandbox runner. I didn't want to invent metrics.

```
📦 [Team Name] (Nov 24 – Dec 1, 2026)
Progress: Shipped the container sandbox runner, which runs untrusted code in isolated containers. [Add metric: e.g., N jobs run, median startup time, N teams onboarded.]
Plans: [Top priority for next week: e.g., roll out to N additional teams, add resource limits/quotas, harden network isolation.]
Problems: [Biggest blocker: e
[result] success · 5 turns · 11.0s
````

![use-skill](shots/02-use-skill.raw.png)

## The 3P update it wrote

```sh
$ head -30 update.md
📦 [Team Name] (Nov 24 – Dec 1, 2026)
Progress: Shipped the container sandbox runner, which runs untrusted code in isolated containers. [Add metric: e.g., N jobs run, median startup time, N teams onboarded.]
Plans: [Top priority for next week: e.g., roll out to N additional teams, add resource limits/quotas, harden network isolation.]
Problems: [Biggest blocker: e.g., cold-start latency, image caching, security review pending, or "None at this time."]
```

![result](shots/03-result.raw.png)
