#!/usr/bin/env python3
"""Check, format and list Rodrigo's 5etools homebrew (The Scrotomantic Tome of Otzuro).

Usage:
  brew.py list  [FILE]   entries by section
  brew.py check [FILE]   JSON, required fields, duplicates and {@tag ...} references
  brew.py fmt   [FILE]   rewrite with the repo's formatting (tabs, original newlines, UTF-8)
  brew.py publish -m MESSAGE [--no-push]
                         fmt + check, commit, push to GitHub (the backup), rebuild the
                         homebrew on the home server (never updates 5etools itself) and
                         verify the site serves the new version; prints links to changed entries

FILE defaults to the single *.json at the repository root. Tag references are checked
against the 5etools site data, found via $FIVETOOLS_SITE or the known install paths.
Exit code 1 means errors; warnings alone exit 0.
"""
import glob
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse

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


EDITION_SECTIONS = ("race", "background")  # 2024 official data marks these "edition": "one"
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
    meta = data.get("_meta", {})
    for k in ("abbreviation", "full", "version"):
        if k not in (meta.get("sources") or [{}])[0]:
            errors.append(f"_meta.sources[0].{k} missing")
    for k in ("dateAdded", "dateLastModified"):
        if not isinstance(meta.get(k), int):
            warnings.append(f"_meta.{k} missing or not an integer (epoch seconds): publish sets it; without it 5etools' Update button never pulls a new version")
    if meta.get("edition") not in ("one", "classic"):
        errors.append('_meta.edition must be "one" (2024 rules) or "classic"')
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
            # A "_copy" entry inherits the rest from its base entry. Only copies of our own entries
            # resolve: copying an official entry (e.g. Ront|OotA) left it unresolved and blanked the
            # whole homebrew in the bestiary (v1.7.0, 2026-12-08). Write official bases out in full.
            if "_copy" in e and src and e["_copy"].get("source") != src:
                errors.append(f"{sec} '{name}': _copy of {e['_copy'].get('name')}|{e['_copy'].get('source')} "
                              "(official source) breaks the homebrew in 5etools; write the full entry instead")
            for k in (["name", "source"] if "_copy" in e else REQUIRED.get(sec, ["name", "source"])):
                if k not in e:
                    errors.append(f"{sec} '{name}': missing '{k}'")
            if src and e.get("source") != src:
                errors.append(f"{sec} '{name}': source is '{e.get('source')}', expected '{src}'")
            if sec in EDITION_SECTIONS and e.get("edition") not in ("one", "classic"):
                warnings.append(f"{sec} '{name}': no \"edition\"; 2024 official {sec}s use \"edition\": \"one\"")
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

AUTHOR = "Rodrigo Dominguez <253790769+rodrigodmngz0-ops@users.noreply.github.com>"
SERVER_SITE = "/srv/apps/5etools/site"
UPDATE = "/srv/homeserver/bin/update-5etools.sh"
PUBLIC_URL = "http://homeserver:5050"
PAGES = {"item": "items.html", "spell": "spells.html", "monster": "bestiary.html", "feat": "feats.html",
         "race": "races.html", "background": "backgrounds.html", "optionalfeature": "optionalfeatures.html",
         "condition": "conditionsdiseases.html", "deity": "deities.html", "object": "objects.html",
         "vehicle": "vehicles.html", "trap": "trapshazards.html", "hazard": "trapshazards.html"}


def git(*args, check=True):
    r = subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)} failed:\n{r.stderr.strip()}")
    return r


def head_data(path):
    rel = os.path.relpath(path, REPO).replace(os.sep, "/")
    r = git("show", f"HEAD:{rel}", check=False)
    return json.loads(r.stdout) if r.returncode == 0 else {}


def stamp_dates(data, old):
    """Set _meta.dateLastModified (epoch seconds) when the content changed: 5etools' homebrew
    manager only pulls a URL-loaded brew whose dateLastModified is newer than its stored copy."""
    meta = data["_meta"]

    def body(d):
        return json.dumps({k: ({kk: vv for kk, vv in v.items() if kk != "dateLastModified"} if k == "_meta" else v)
                           for k, v in d.items()}, sort_keys=True, ensure_ascii=False)

    if not isinstance(meta.get("dateAdded"), int):
        first = git("log", "--reverse", "--format=%ct", check=False).stdout.split()
        meta["dateAdded"] = int(first[0]) if first else int(time.time())
    if body(data) != body(old) or not isinstance(meta.get("dateLastModified"), int):
        meta["dateLastModified"] = int(time.time())
        print("dateLastModified:", meta["dateLastModified"])


def changed_entries(data, old):
    out = []
    for sec, entries in data.items():
        if sec == "_meta" or not isinstance(entries, list):
            continue
        before = {e.get("name"): e for e in old.get(sec, [])}
        for e in entries:
            if before.get(e.get("name")) != e:
                out.append((sec, e.get("name"), e.get("source", "")))
        names = {e.get("name") for e in entries}
        out += [(sec, n, None) for n in before if n not in names]
    return out


def entry_url(sec, name, source):
    page = PAGES.get(sec)
    if not page or source is None:
        return None
    return f"{PUBLIC_URL}/{page}#{urllib.parse.quote(name.lower())}_{urllib.parse.quote(source.lower())}"


def on_server():
    return os.path.isdir(os.path.join(SERVER_SITE, "data"))


def server_run(cmd):
    argv = ["bash", "-c", cmd] if on_server() else ["ssh", "homeserver", cmd]
    r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr).strip()


def cmd_publish(path, args):
    if "-m" not in args or args.index("-m") + 1 >= len(args):
        sys.exit("publish needs -m MESSAGE")
    message = args[args.index("-m") + 1]
    push = "--no-push" not in args

    raw, data = load(path)
    old = head_data(path)
    stamp_dates(data, old)
    cmd_fmt(path, raw, data)
    if cmd_check(data):
        sys.exit("not published: fix the errors above")
    changes = changed_entries(data, old)

    git("pull", "--ff-only", "-q")
    git("add", "--", os.path.relpath(path, REPO))
    if git("diff", "--cached", "--quiet", check=False).returncode:
        git("-c", "user.name=Rodrigo Dominguez", "-c", "user.email=253790769+rodrigodmngz0-ops@users.noreply.github.com",
            "commit", "-q", f"--author={AUTHOR}", "-m", message)
        print("committed:", git("log", "-1", "--format=%h %s").stdout.strip())
    else:
        print("nothing new to commit")
    head = git("rev-parse", "HEAD").stdout.strip()

    pushed = False
    if push:
        r = git("push", "-q", check=False)
        pushed = r.returncode == 0
        print("pushed to GitHub (backup)" if pushed else f"PUSH FAILED: {r.stderr.strip()}")
    ahead = git("rev-list", "--count", "@{u}..HEAD", check=False).stdout.strip()

    if not on_server() and ahead not in ("", "0"):
        sys.exit("not on GitHub yet, so the server cannot get it: push first, then run publish again")
    # A commit GitHub lacks can only go live on the server itself, from its working copy.
    mode = "--no-pull" if on_server() and ahead not in ("", "0") else "--brew"
    brew = "/srv/apps/5etools/ScrotomanticTome"
    fname = os.path.basename(path)
    served = f"http://127.0.0.1:5050/homebrew/{urllib.parse.quote(fname)}"
    code, out = server_run(
        f"{UPDATE} {mode} >/dev/null && git -C {brew} rev-parse HEAD"
        f" && curl -sf '{served}' | sha256sum | cut -d' ' -f1"
        f" && sha256sum '{brew}/{fname}' | cut -d' ' -f1")
    lines = out.splitlines()
    if code or len(lines) < 3:
        sys.exit(f"SERVER REBUILD FAILED:\n{out}")
    server_head, served_sha, disk_sha = lines[-3:]
    if server_head != head or served_sha != disk_sha:
        sys.exit(f"SERVER NOT UPDATED: server at {server_head[:7]}, expected {head[:7]}; served file matches disk: {served_sha == disk_sha}")
    version = data["_meta"]["sources"][0].get("version")
    print(f"live on {PUBLIC_URL}: v{version} ({head[:7]}){'' if pushed or not push else ' - NOT backed up on GitHub'}")
    for sec, name, source in changes:
        url = entry_url(sec, name, source)
        print(f"  {sec} {name}: {'removed' if source is None else url or '(no direct page)'}")
    return 0


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("list", "check", "fmt", "publish"):
        sys.exit(__doc__)
    if sys.argv[1] == "publish":
        return cmd_publish(homebrew_file(None), sys.argv[2:])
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
