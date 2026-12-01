## What and why

## How it was tested

- [ ] `python3 -m unittest discover tests`
- [ ] End-to-end (needed if runner, drivers, images or network changed): runtime / OS:
  - [ ] `e2e_cowsay` → verified
  - [ ] `e2e_isolation` → failed, all escape attempts fail
  - [ ] nothing left after the run (`sbx gc` finds nothing)

## Docs

- [ ] `docs/` updated (English). `docs/ko/` optional.
