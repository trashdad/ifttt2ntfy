# AGENTS.md

Rules for any agent, bot or person working in this repo.

## Hard rules

1. The repo is public. Never write a real host name, domain, IP, account name, email address, password or token into a tracked file. Use only `https://ntfy.example.com`, `root@ntfy-host`, `you@example.com`, `192.0.2.x`.
2. Real values live in git-ignored `.env`, `secrets/`, `state/`, `out/`, `local/`. Never `git add -f` them. Never print them.
3. Python 3.11+ standard library only. No pip installs.
4. Always pass `encoding="utf-8"` when opening a text file.
5. Do one task card at a time. Change only the files the card lists.
6. Keep signatures and test values exactly as the card gives them.

## How to do a coding task

1. Write the test file from the card.
2. Run the card's test command. It must fail (ImportError or FAIL).
3. Write the module.
4. Run the card's test command, then the full suite: `python -m unittest discover -s tests -t . -v`. Both must end with `OK`.
5. Commit with the card's commit command. If the pre-commit hook blocks the commit, remove the leaked value. Never use `--no-verify`.
6. If a test still fails after three attempts, stop and report the failing output. Do not change the test.

## Test conventions

- Run from the repo root (`python3` where `python` is absent).
- `tests/helpers.py` gives `TmpCase`, `CliCase`, `DashCase`, `make_settings`, `FakeRunner`, `FakeOpener`. Do not edit it.
- Tests never run `ssh` and use no network except `127.0.0.1`.
