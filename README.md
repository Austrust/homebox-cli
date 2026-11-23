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

```bash
scripts/install-cli.sh
homebox status
```

The CLI reads `$HOMEBOX_CONFIG` or `~/.config/homebox/config.json` with `url`,
`api_key`, and `tenant`. Never commit that config or a filled-in
`references/local-context.md`; both stay out of this repository.
