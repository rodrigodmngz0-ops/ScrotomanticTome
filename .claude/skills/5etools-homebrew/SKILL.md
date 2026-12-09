---
name: 5etools-homebrew
description: Add or edit content (items, spells, monsters, feats, species, backgrounds, house rules) in Rodrigo's 5etools homebrew "The Scrotomantic Tome of Otzuro", back it up on GitHub and rebuild his self-hosted 5etools so the change shows right away. Use when Rodrigo asks to add, change, fix or remove homebrew content, to publish or rebuild the homebrew, or asks what the homebrew contains. All custom D&D content goes here, never into the 5etools fork.
---

# 5etools homebrew (The Scrotomantic Tome of Otzuro)

One JSON file in 5etools homebrew format, in the public GitHub repo `rodrigodmngz0-ops/ScrotomanticTome` (source `ScrotomanticTome`, abbreviation STO). It loads automatically in the self-hosted 5etools: **http://homeserver:5050** (Tailscale) or **http://192.168.0.157:5050** (home LAN).

| Where | Repo checkout |
| --- | --- |
| Home server (WhatsApp relay, SSH) | `/srv/apps/5etools/ScrotomanticTome` (site: `/srv/apps/5etools/site`) |
| Windows | `D:\OneDrive\Documents\AI\DnD\ScrotomanticTome` (site data: `D:\OneDrive\Documents\AI\DnD\5etools-src`) |

`scripts/brew.py` (this folder) lists, checks, formats and publishes the file. Server setup and updates: `/srv/homeserver/docs/5ETOOLS.md`.

## Rules

- **The repo is public.** Everything pushed is visible to anyone. Never put DM secrets, campaign spoilers, private notes or personal data in an entry. Mechanics and player-facing flavor only.
- **Never invent mechanics.** If the request lacks something the entry needs (rarity, attunement, action type, charges and recharge, damage, DC or attack bonus, range, duration, level, school), ask Rodrigo once with a short list. Do not fill gaps from campaign prep notes unless he says to. Leaving a number out is fine when he asks for it (for example no fixed attack bonus).
- **Names:** new items use Spanish names and Spanish text (Rodrigo, 2026-12-07). Keep existing entries' names as they are unless he asks.
- **2024 rules:** tag official content with its 2024 source, e.g. `{@spell Shatter|XPHB}`, `{@action Magic|XPHB}`, `{@variantrule Bonus Action|XPHB}`, `{@condition Blinded|XPHB}`. Without a source 5etools links the 2014 version. Dice and numbers: `{@damage 7d8}`, `{@dice 1d3}`, `{@dc 18}`, `{@hit 5}`.
- **`_meta`:** keep `"edition": "one"` (2024 rules). `publish` stamps `dateAdded` and `dateLastModified` (epoch seconds); never hand-edit them. 5etools' *Manage Homebrew* Update button only replaces a URL-loaded copy when `dateLastModified` is newer, so other browsers and mirrors get changes only through it (Rodrigo confirmed 2026-12-08: Update, then reload the page). There is no automatic update. New species (`race`) and backgrounds also need `"edition": "one"`, like the 2024 official ones.
- **Field shapes:** copy them from a comparable official entry in the site data (`data/items.json`, `data/spells/spells-xphb.json`, `data/bestiary/bestiary-xmm.json`). Examples in this file: *Piedra del Trueno* (charges, recharge, attached spells) and *Corazón de Primavera* (consumable doses).
- A clear request to add, change or remove an entry authorizes publishing that change. Removing an entry or rewriting one beyond what was asked needs his explicit yes.

## Workflow

GitHub is the backup; the site changes only when `publish` rebuilds it. `publish` never updates 5etools itself (a new 5etools release is installed only when Rodrigo asks: `/srv/homeserver/bin/update-5etools.sh` with no option).

1. **Sync:** `git -C <checkout> pull --ff-only`. Work on the server when Rodrigo writes from the phone, on Windows otherwise; never edit both checkouts at once.
2. **Edit** the JSON with a short Python script (load, change, dump), never by hand-splicing text. Put new entries in their section (`item`, `spell`, `monster`, `feat`, `race`, `background`, `optionalfeature`...; create the section if missing). Every entry needs `"source": "ScrotomanticTome"`.
3. **Version:** bump `_meta.sources[0].version`: patch (1.3.1 → 1.3.2) for fixes, minor (1.3 → 1.4) for new entries.
4. **Check:** `python3 scripts/brew.py check` (Windows: `python`). Errors must be fixed. Read every warning: an unknown or source-less tag is usually a real mistake.
5. **Publish and rebuild:** `python3 scripts/brew.py publish -m "Add item: <name> (v1.4)"`. It formats, checks, commits as Rodrigo, pushes to GitHub, rebuilds the homebrew on the server (`update-5etools.sh --brew`, over SSH from Windows) and confirms the site serves exactly that commit. It prints a link per changed entry. Both machines can push. If the push fails: on the server the change still goes live from the working copy and the output says it is not backed up (tell Rodrigo); on Windows nothing goes live until the push works.
6. **Verify the render**, not just the JSON. Open each printed link (on the server use `http://127.0.0.1:5050/...` in the `browser` tools, new tab, close it after; on Windows the built-in browser). Wait a few seconds for the list to load, then read the stat block. Also open one untouched entry to confirm the rest of the homebrew still loads. The server sends the homebrew with `Cache-Control: no-cache`, so a normal reload shows the change.
7. **Report** briefly (WhatsApp-short): what changed, version, backed up or not, and the link to the entry.
