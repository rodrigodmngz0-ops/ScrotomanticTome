---
name: 5etools-homebrew
description: Add or edit entries (items, spells, monsters) in Rodrigo's 5etools homebrew "The Scrotomantic Tome of Otzuro" and publish them to his self-hosted 5etools. Use when Rodrigo asks to add, change, fix or remove a homebrew item, spell or creature, or asks what the homebrew contains.
---

# 5etools homebrew (The Scrotomantic Tome of Otzuro)

One JSON file in 5etools homebrew format, in the public GitHub repo `rodrigodmngz0-ops/ScrotomanticTome` (source `ScrotomanticTome`, abbreviation STO). It loads automatically in the self-hosted 5etools: **http://homeserver:5050** (Tailscale) or **http://192.168.0.157:5050** (home LAN).

| Where | Repo checkout |
| --- | --- |
| Home server (WhatsApp relay, SSH) | `/srv/apps/5etools/ScrotomanticTome` (site: `/srv/apps/5etools/site`) |
| Windows | `D:\OneDrive\Documents\AI\DnD\ScrotomanticTome` (site data: `D:\OneDrive\Documents\AI\DnD\5etools-src`) |

`scripts/brew.py` (this folder) lists, checks and formats the file. Server setup and updates: `/srv/homeserver/docs/5ETOOLS.md`.

## Rules

- **The repo is public.** Everything pushed is visible to anyone. Never put DM secrets, campaign spoilers, private notes or personal data in an entry. Mechanics and player-facing flavor only.
- **Never invent mechanics.** If the request lacks something the entry needs (rarity, attunement, action type, charges and recharge, damage, DC or attack bonus, range, duration, level, school), ask Rodrigo once with a short list. Do not fill gaps from campaign prep notes unless he says to. Leaving a number out is fine when he asks for it (for example no fixed attack bonus).
- **Names:** new items use Spanish names and Spanish text (Rodrigo, 2026-12-07). Keep existing entries' names as they are unless he asks.
- **2024 rules:** tag official content with its 2024 source, e.g. `{@spell Shatter|XPHB}`, `{@action Magic|XPHB}`, `{@variantrule Bonus Action|XPHB}`, `{@condition Blinded|XPHB}`. Without a source 5etools links the 2014 version. Dice and numbers: `{@damage 7d8}`, `{@dice 1d3}`, `{@dc 18}`, `{@hit 5}`.
- **Field shapes:** copy them from a comparable official entry in the site data (`data/items.json`, `data/spells/spells-xphb.json`, `data/bestiary/bestiary-xmm.json`). Examples in this file: *Piedra del Trueno* (charges, recharge, attached spells) and *Corazón de Primavera* (consumable doses).
- A clear request to add, change or remove an entry authorizes publishing that change. Removing an entry or rewriting one beyond what was asked needs his explicit yes.

## Workflow

1. **Sync:** `git -C <checkout> pull --ff-only`.
2. **Edit** the JSON with a short Python script (load, change, dump), never by hand-splicing text. Put new entries in their section (`item`, `spell`, `monster`; create the section if missing). Every entry needs `"source": "ScrotomanticTome"`.
3. **Version:** bump `_meta.sources[0].version`: patch (1.3.1 → 1.3.2) for fixes, minor (1.3 → 1.4) for new entries.
4. **Format and check:** `python3 scripts/brew.py fmt` then `python3 scripts/brew.py check`. Errors must be fixed. Read every warning: an unknown or source-less tag is usually a real mistake.
5. **Publish:** commit as `Rodrigo Dominguez <253790769+rodrigodmngz0-ops@users.noreply.github.com>` with a one-line message naming the entries, then `git push`. If the push is refused (no write key on this machine), keep the commit and tell Rodrigo it is live on the server but not yet on GitHub.
6. **Load on the server:** `/srv/homeserver/bin/update-5etools.sh` (from Windows: `ssh homeserver /srv/homeserver/bin/update-5etools.sh`). After a refused push use `--no-pull`: the site already reads the working-copy file.
7. **Verify the render**, not just the JSON. Open each changed entry: `http://127.0.0.1:5050/items.html#<name>_scrotomantictome` (`spells.html`, `bestiary.html`; name lowercase and URL-encoded) with the server's `browser` tools (new tab, close it after) or, on Windows, the built-in browser at `http://homeserver:5050`. Wait a few seconds for the list to load, then read the stat block. Also open one untouched entry to confirm the rest of the homebrew still loads. A browser cache can hide a change: reload.
8. **Report** briefly (WhatsApp-short): what changed, version, pushed or not, and the link to the entry.
