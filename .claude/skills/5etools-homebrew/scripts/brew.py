#!/usr/bin/env python3
"""Check, format and list Rodrigo's 5etools homebrew (The Scrotomantic Tome of Otzuro).

Usage:
  brew.py list  [FILE]   entries by section
  brew.py check [FILE]   JSON, required fields, duplicates and {@tag ...} references
  brew.py fmt   [FILE]   rewrite with the repo's formatting (tabs, original newlines, UTF-8)

FILE defaults to the single *.json at the repository root. Tag references are checked
against the 5etools site data, found via $FIVETOOLS_SITE or the known install paths.
Exit code 1 means errors; warnings alone exit 0.
"""
import glob
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
SITE_CANDIDATES = [
    os.environ.get("FIVETOOLS_SITE", ""),
    "/srv/apps/5etools/site",                                  # home server
    os.path.join(REPO, "..", "5etools-src"),                   # Windows: DnD\5etools-src
]
REQUIRED = {
    "item": ["name", "source", "rarity", "entries"],
    "spell": ["name", "source", "level", "school", "time", "range", "components", "duration", "entries"],
    "monster": ["name", "source", "size", "type", "ac", "hp", "speed", "str", "dex", "con", "int", "wis", "cha", "cr"],
}
TAG_RE = re.compile(r"\{@(spell|item|creature|condition|action|variantrule|status|sense|skill) ([^}|]+)(?:\|([^}|]*))?[^}]*\}")


def homebrew_file(arg):
    if arg:
        return arg
    found = sorted(glob.glob(os.path.join(REPO, "*.json")))
    if len(found) != 1:
        sys.exit(f"expected one *.json at {REPO}, found {len(found)}: pass FILE")
    return found[0]


def load(path):
    raw = open(path, encoding="utf-8", newline="").read()
    return raw, json.loads(raw)


def norm(s):
    return unicodedata.normalize("NFC", s).strip().lower()


def site_dir():
    for c in SITE_CANDIDATES:
        if c and os.path.isdir(os.path.join(c, "data")):
            return os.path.abspath(c)
    return None


def site_index(site):
    """{tag: {(name, source)}} from the 5etools data files."""
    idx = {k: set() for k in ("spell", "item", "creature", "condition", "action", "variantrule", "status", "sense", "skill")}
    d = os.path.join(site, "data")

    def add(tag, path, key):
        try:
            for e in json.load(open(path, encoding="utf-8")).get(key, []):
                idx[tag].add((norm(e["name"]), norm(e.get("source", ""))))
        except (OSError, ValueError):
            pass

    for f in glob.glob(os.path.join(d, "spells", "spells-*.json")):
        add("spell", f, "spell")
    for f in glob.glob(os.path.join(d, "bestiary", "bestiary-*.json")):
        add("creature", f, "monster")
    add("item", os.path.join(d, "items.json"), "item")
    add("item", os.path.join(d, "items-base.json"), "baseitem")
    add("condition", os.path.join(d, "conditionsdiseases.json"), "condition")
    add("status", os.path.join(d, "conditionsdiseases.json"), "status")
    add("action", os.path.join(d, "actions.json"), "action")
    add("variantrule", os.path.join(d, "variantrules.json"), "variantrule")
    add("sense", os.path.join(d, "senses.json"), "sense")
    add("skill", os.path.join(d, "skills.json"), "skill")
    return idx


SECTION_TAG = {"spell": "spell", "item": "item", "monster": "creature"}
DEFAULT_SOURCE = {"spell": "phb", "item": "dmg", "creature": "mm", "condition": "phb", "action": "phb",
                  "variantrule": "dmg", "status": "phb", "sense": "phb", "skill": "phb"}


def cmd_list(data):
    for sec, entries in data.items():
        if sec == "_meta":
            continue
        print(f"{sec} ({len(entries)}):")
        for e in entries:
            print(f"  - {e.get('name')}")


def cmd_check(data):
    errors, warnings = [], []
    try:
        src = data["_meta"]["sources"][0]["json"]
        print(f"source {src} v{data['_meta']['sources'][0].get('version')}")
    except (KeyError, IndexError):
        errors.append("_meta.sources[0].json missing")
        src = None
    own = {}
    for sec, entries in data.items():
        if sec == "_meta":
            continue
        if not isinstance(entries, list):
            errors.append(f"{sec}: not a list")
            continue
        seen = set()
        for e in entries:
            name = e.get("name", "<no name>")
            for k in REQUIRED.get(sec, ["name", "source"]):
                if k not in e:
                    errors.append(f"{sec} '{name}': missing '{k}'")
            if src and e.get("source") != src:
                errors.append(f"{sec} '{name}': source is '{e.get('source')}', expected '{src}'")
            if norm(name) in seen:
                errors.append(f"{sec} '{name}': duplicate name")
            seen.add(norm(name))
            if sec in SECTION_TAG:
                own.setdefault(SECTION_TAG[sec], set()).add((norm(name), norm(src or "")))
    site = site_dir()
    if not site:
        warnings.append("5etools site data not found: tag references not checked")
    else:
        idx = site_index(site)
        text = json.dumps({k: v for k, v in data.items() if k != "_meta"}, ensure_ascii=False)
        for tag, name, tsrc in TAG_RE.findall(text):
            if not tsrc:
                warnings.append(f"{{@{tag} {name}}} has no source: 5etools links the 2014 version; add |XPHB (or the right source) for 2024 rules")
            key = (norm(name), norm(tsrc) if tsrc else DEFAULT_SOURCE[tag])
            if key in idx[tag] or key in own.get(tag, set()):
                continue
            warnings.append(f"{{@{tag} {name}{'|' + tsrc if tsrc else ''}}} not found in 5etools data")
    for w in warnings:
        print("WARNING:", w)
    for e in errors:
        print("ERROR:", e)
    print("OK" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


def cmd_fmt(path, raw, data):
    nl = "\r\n" if "\r\n" in raw else "\n"
    out = json.dumps(data, indent="\t", ensure_ascii=False).replace("\n", nl) + nl
    if out != raw:
        open(path, "w", encoding="utf-8", newline="").write(out)
        print("formatted", path)
    else:
        print("already formatted")


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("list", "check", "fmt"):
        sys.exit(__doc__)
    path = homebrew_file(sys.argv[2] if len(sys.argv) > 2 else None)
    try:
        raw, data = load(path)
    except ValueError as e:
        print("ERROR: invalid JSON:", e)
        return 1
    if sys.argv[1] == "list":
        cmd_list(data)
    elif sys.argv[1] == "check":
        return cmd_check(data)
    else:
        cmd_fmt(path, raw, data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
