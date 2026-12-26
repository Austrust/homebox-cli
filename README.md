# homebox-cli

A self-contained Codex/agent skill for reading and editing a HomeBox inventory
through its REST API, using the bundled dependency-free `homebox` Python CLI.

- [SKILL.md](SKILL.md): when and how an agent should use the skill.
- [references/api.md](references/api.md): endpoint map, entity fields, and API quirks.
- [references/local-context.example.md](references/local-context.example.md): template for
  a machine-local deployment note (instance URL, collections, credential location).
- [scripts/homebox.py](scripts/homebox.py): the CLI itself; `scripts/install-cli.sh`
  links it into `~/.local/bin/homebox`.

## Use from codex-skills

This repository is consumed as the `repos/homebox-cli` submodule of
[Austrust/codex-skills](https://github.com/Austrust/codex-skills), which installs
it into `~/.agents/skills/homebox-cli` (or `~/.codex/skills/`).

## Local setup

Run the bundled script from this skill's directory. A separate `homebox` on
`PATH` can shadow the optional link created by `scripts/install-cli.sh`.

```bash
python3 scripts/homebox.py --version    # homebox-cli 1.1.0
python3 scripts/homebox.py status
python3 scripts/homebox.py whoami
```

The CLI reads `$HOMEBOX_CONFIG` or `~/.config/homebox/config.json` with `url`,
`api_key`, and `tenant`. Create the key yourself in HomeBox **Profile → API Keys**.
With `HOMEBOX_API_KEY` supplied privately, run `python3 scripts/homebox.py config init --url <instance-url> --tenant <collection-uuid>`.
Use a private directory. On POSIX the CLI writes a mode `600` file and leaves
existing directory permissions unchanged. Keep credentials out of arguments,
logs, `references/local-context.md` and Git.

Preview inventory writes with `--dry-run`. See [SKILL.md](SKILL.md) for the
redaction rules, deletion safeguards and examples. Run the offline write checks
with `python3 -B scripts/test_homebox.py -v`.
