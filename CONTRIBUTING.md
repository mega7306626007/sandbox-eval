# 🤝 Contributing

<sub>[← README](README.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Security policy](SECURITY.md) · [Discussions](https://github.com/spro1/sandbox-eval/discussions)</sub>

Thanks for helping. This project runs untrusted code on people's machines, so changes are judged first on whether they keep the host safe, and second on whether they keep the code small.

## Where to start

| You want to… | Go to |
| --- | --- |
| Ask a question or share an evaluation result | [Discussions](https://github.com/spro1/sandbox-eval/discussions) |
| Report a bug | [New issue → Bug report](https://github.com/spro1/sandbox-eval/issues/new/choose) |
| Suggest a feature | [New issue → Feature request](https://github.com/spro1/sandbox-eval/issues/new/choose) |
| Pick something to work on | [`good first issue`](https://github.com/spro1/sandbox-eval/labels/good%20first%20issue) · [`help wanted`](https://github.com/spro1/sandbox-eval/labels/help%20wanted) · [roadmap](ROADMAP.md) |
| Report a sandbox escape | [SECURITY.md](SECURITY.md) (private, never a public issue) |

Comment on an issue before starting larger work, so two people do not build the same thing. Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Good first contributions

- **Run the end-to-end tests on another runtime** (Docker, nerdctl, Linux hosts) and post the results in [#1](https://github.com/spro1/sandbox-eval/issues/1).
- **Add a network profile** (`profiles/<name>.txt`) or a **base image** (`images/base-<name>/`). See the [development guide](docs/development.md#extending).
- **Share an evaluation** that exposed a bug: attach `report.json` and `logs/steps.jsonl` (check them for secrets first).

## Setup

You need Python 3.10+ and one container runtime. There are no Python dependencies.

```sh
git clone https://github.com/spro1/sandbox-eval.git && cd sandbox-eval
python3 -m unittest discover tests          # unit tests, no runtime needed
scripts/sbx run tests/e2e_cowsay.json       # end-to-end, needs a runtime
```

## Workflow

1. Fork the repository and create a branch from `main` (`git switch -c add-crates-profile`).
2. Make the change with its tests and docs (see the checklist below).
3. Open a pull request against `main`. The template asks how you tested it.
4. CI runs the unit tests on Python 3.10 and 3.12 and validates every test plan. For a first contribution, a maintainer approves the CI run first.
5. Pull requests are merged with **squash merge** once CI passes and review comments are resolved; the pull request title becomes the commit title, so write it as one (`Add crates network profile`).

`main` is protected: no direct pushes from contributors, no force pushes, CI must pass on an up-to-date branch, and history stays linear.

## Before you open a pull request

- [ ] `python3 -m unittest discover tests` passes.
- [ ] If you touched the runner, drivers, images or network code: `tests/e2e_cowsay.json` gives `verified` and `tests/e2e_isolation.json` gives `failed` with all four escape attempts failing, and `sbx gc` finds nothing left over. Say which runtime and OS you used.
- [ ] New logic has a unit test. Anything that parses tool output or writes host files has a test with hostile input.
- [ ] Docs in `docs/` are updated in English. Updating `docs/ko/` is welcome but optional; a maintainer can follow up.

## Ground rules for code

- **Standard library only** on the host side. No new Python dependencies.
- **Call runtimes with argument lists**, never shell strings. Plan commands run only inside the sandbox.
- **Treat all repository and tool output as untrusted.** Escape it in HTML, never execute it on the host, never feed it back as instructions.
- **Defaults stay the safest setting.** Anything that widens network access or relaxes isolation must be opt-in behind an `--allow-*` flag and recorded in the report.
- Keep changes small and focused; one concern per pull request.

## License

By contributing, you agree that your contributions are licensed under the [Apache License 2.0](LICENSE).

## Commit messages

Short imperative subject (`Add crates network profile`), then a body explaining why if it is not obvious. Reference issues with `#N`.

## Reporting security issues

Do not open a public issue for a sandbox escape, a way to reach the network when it should be blocked, or a way to write outside the results folder. Follow [SECURITY.md](SECURITY.md).
