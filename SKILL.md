---
name: homebox-cli
description: Inspect and edit the HomeBox inventory (items, locations, tags, photos/attachments, maintenance records) through its REST API with the bundled dependency-free `homebox` CLI. Use for "where is <device>", adding or editing equipment, moving things between locations, attaching photos/manuals, recording maintenance, CSV export, and collection statistics; triggers on 设备台账, 库存, 物品, 位置, HomeBox.
---

# HomeBox CLI

The bundled [HomeBox CLI](scripts/homebox.py) uses the Python standard library to access HomeBox v0.27.x through `/api/v1`. It resolves references and merges changes into fresh entity details before a full replacement.

Use it instead of hand-written curl for normal inventory work.

## Setup on this machine

1. If present, read `references/local-context.md` for the instance URL, config location and collections. Keep credential values private.
2. Always run `python3 <skill-dir>/scripts/homebox.py` from this skill. An unrelated `homebox` on `PATH` can take precedence over the local link. In Bash, start in this skill's directory and define the shorthand used below in the same shell.
3. Verify the bundled version, collection and authenticated user before changing inventory.

```bash
homebox_script="$PWD/scripts/homebox.py"
homebox_skill() { python3 "$homebox_script" "$@"; }
homebox_skill --version     # homebox-cli 1.1.0
homebox_skill status
homebox_skill whoami
```

The CLI reads `$HOMEBOX_CONFIG` or `~/.config/homebox/config.json` (`url`, `api_key`, `tenant`). `HOMEBOX_URL`, `HOMEBOX_API_KEY`, `HOMEBOX_TENANT` override the file. Global flags override the environment on either side of the subcommand. Avoid `--api-key` because arguments can appear in logs and process listings. Use a private config or securely injected environment variable.

## Command map

| Intent | Command |
|---|---|
| Search everything | `homebox_skill search 示波器` |
| List/filter items | `homebox_skill list --location 实验室A --tag 待维修` |
| Location hierarchy | `homebox_skill tree --with-items` |
| Inspect one entity | `homebox_skill show <UUID, 000-001, or unique name>` |
| Create an item | `homebox_skill item add "示波器 X1" --location "实验室A" --tag 待维修 --model X1` |
| Create a location | `homebox_skill location add "3号柜" --parent "实验室A"` |
| Edit fields | `homebox_skill update "示波器 X1" --serial SN001 --purchase-price 1200 --purchase-date 2026-11-21` |
| Move | `homebox_skill move "示波器 X1" --to "3号柜"` |
| Preview deletion | `homebox_skill delete <ref> --dry-run` |
| Tags | `homebox_skill tag list`, `homebox_skill tag add 待维修`, `homebox_skill tag delete <UUID> --dry-run` |
| Photo / attachment | `homebox_skill attach "示波器 X1" ./photo.jpg --primary` |
| Maintenance | `homebox_skill maintenance add "示波器 X1" --name 校准 --completed 2026-11-21 --cost 120`, `homebox_skill maintenance list <ref>` |
| CSV export | `homebox_skill export -o inventory.csv` (stdout without `-o`) |
| Statistics | `homebox_skill stats` |
| QR image | `homebox_skill qrcode "示波器 X1" -o label.jpg` |
| API keys | `homebox_skill keys list`, `homebox_skill keys delete <UUID> --dry-run` |

Use `--json` for structured inventory results. Live results may contain private details. If a reference is ambiguous or search results are incomplete (exit `5`), verify the UUID before retrying. Asset IDs are accepted as `000-001` or `'#000-001'`.

Add `--dry-run` to API writes or `config init`. Previews can issue GET requests. For `move` and `update`, inspect the resolved UUID, `changed` fields and `changes` before/after values. Names, models, manufacturers, quantities and relationship IDs remain visible. Notes, serial numbers, prices and custom fields are masked. Attachment previews show size and options. Creation with `--field` previews the follow-up GET and PUT because the new UUID and server defaults are unknown.

Writable content: item/location names, descriptions, quantity, serial/model/
manufacturer, asset ID, purchase price/date/source, warranty expiry/details,
notes, tags, custom fields (as text), parent/location, archived flag; tags with
name/description/color/parent; attachments of any file type (photos default to
`photo`, 10 MB server default cap); maintenance entries; API key revocation. The CLI
cannot create entity types, collections, members, or import CSV; sold fields,
insurance, lifetime-warranty and template/label features are UI/API-only.

## Operating rules

- Read before writing. Verify the target with `search`, `show` or `tree`, preview the write, then verify the result and report the UUID. If creation succeeds but the follow-up fails, inspect the returned UUID before retrying.
- Delete only the exact object the user requested. Preview without `--yes`, verify the UUID, then use `--yes` for execution. HomeBox cascades entity deletion. If children exist, review the subtree and use `--cascade` only with explicit authorization covering descendants. Tag and key deletion require a UUID from the matching list.
- Moving a location changes the parent of everything under it. Confirm the target with `show` first; the CLI refuses to move a location under an item.
- Use `update` for individual fields. The CLI fetches details again on execution. If the target changed since preview, review it again before proceeding. Concurrent edits between GET and PUT can be overwritten.
- `--tag` on `update` replaces the whole tag set. Use `--clear-tags` to remove all tags. Tags must already exist.
- Writes normally do not need extra confirmation, but never invent inventory data: if a serial, location, or owner is unknown, leave the field empty and say so.
- The user creates keys in HomeBox **Profile → API Keys**. `keys create` is disabled. `keys list` shows metadata only. Never request a token in chat, print it, or store it in a repository. Keep the local config private (POSIX mode `600`).
- Exit codes: `0` ok, `1` error, `2` usage / missing confirmation, `3` auth, `4` not found, `5` ambiguous reference.

## Common sequences

Add a shelf and an item on it:

```bash
homebox_skill location add "3号柜" --parent "实验室A"
homebox_skill item add "信号发生器 DG1022" --location "3号柜" --manufacturer RIGOL --model DG1022 --tag 已校准
```

Attach a photo, then verify:

```bash
homebox_skill attach "信号发生器 DG1022" ./dg1022.jpg --primary
homebox_skill show "信号发生器 DG1022"
```

Move an item after checking both ends:

```bash
homebox_skill show "信号发生器 DG1022"
homebox_skill show "4号柜"
homebox_skill move "信号发生器 DG1022" --to "4号柜" --dry-run
# After reviewing the parent change, execute and verify.
homebox_skill move "信号发生器 DG1022" --to "4号柜"
homebox_skill show "信号发生器 DG1022"
```

## Reference

- [references/api.md](references/api.md): endpoint list, entity model, field formats, and API-level quirks and limits.
- [references/local-context.example.md](references/local-context.example.md): template when configuring another machine.
