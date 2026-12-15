"""Validate every entry and build the dist/ training files.

Layout:
    data/<NN>_<category>/README.md             what belongs in the category
    data/<NN>_<category>/<slug>/entry.json     the entry (see schema/entry.schema.json)
    data/<NN>_<category>/<slug>/images/x.png   an image
    data/<NN>_<category>/<slug>/images/x.txt   its description (same name, .txt)

    data/physics.json                          default physics numbers entries point to
    data/tiers.json                            ordered difficulty tier names for params.tiers

The number prefix sets the learning order; the category name is the folder name without it.
An entry's id is <category>.<slug>.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DIST = ROOT / "dist"
SCHEMA = json.loads((ROOT / "schema" / "entry.schema.json").read_text(encoding="utf-8"))
REQUIRED = SCHEMA["required"]
ALLOWED = set(SCHEMA["properties"])
SECTION_PROPS = SCHEMA["properties"]["sections"]["properties"]
SECTIONS = list(SECTION_PROPS)
INPUT_KEYS = list(SECTION_PROPS["inputs"]["properties"])
FOLDER_RE = re.compile(r"^(\d\d)_([a-z0-9_]+)$")
ID_RE = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
PHYSICS = json.loads((DATA / "physics.json").read_text(encoding="utf-8"))
TIERS = json.loads((DATA / "tiers.json").read_text(encoding="utf-8"))["tiers"]
SYSTEM = "You are an expert Roblox obby player. You know how every obstacle, jump, trick and mechanic works and how to complete it."
TITLES = {
    "recognize": "How to recognise it", "ai_perception": "Spotting it from screenshots", "how_it_works": "How it works", "when_to_use": "When to use it",
    "inputs": "Inputs", "timing": "Timing", "camera": "Camera", "failures": "Common failures",
    "variants": "Setups", "r6_vs_r15": "R6 vs R15", "game_changes": "When the game changes the settings",
    "reliability": "Reliability and legitimacy",
}


def check_sections(s, where, errors):
    if not isinstance(s, dict):
        errors.append(f"{where} sections must be an object")
        return
    for k in s:
        if k not in SECTION_PROPS:
            errors.append(f"{where} unknown section '{k}' (allowed: {', '.join(SECTIONS)})")
    if not str(s.get("how_it_works", "")).strip():
        errors.append(f"{where} sections.how_it_works is required")
    for k in SECTIONS:
        if k not in s:
            continue
        v = s[k]
        if k == "inputs":
            if not isinstance(v, dict) or any(x not in INPUT_KEYS or not isinstance(v[x], str) for x in v):
                errors.append(f"{where} sections.inputs must be {{pc, mobile, controller}} strings")
        elif k == "failures":
            if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v):
                errors.append(f"{where} sections.failures must be a list of strings")
        elif k == "variants":
            if not isinstance(v, list) or not all(isinstance(x, dict) and x.get("setup") and x.get("description") and set(x) <= {"setup", "description"} for x in v):
                errors.append(f"{where} sections.variants must be a list of {{setup, description}}")
        elif not isinstance(v, str) or not v.strip():
            errors.append(f"{where} sections.{k} must be a non-empty string")


def check_params(pr, where, errors):
    if not isinstance(pr, dict) or set(pr) - {"values", "tiers"}:
        errors.append(f"{where} params may only hold values and tiers")
        return
    for v in pr.get("values", []):
        if not isinstance(v, dict) or not v.get("name") or v.get("value") in (None, "") or set(v) - {"name", "value", "unit", "note"}:
            errors.append(f"{where} params.values items need name and value (optional unit, note)")
    tr = pr.get("tiers")
    if tr is not None:
        if not isinstance(tr, dict) or not tr.get("measure") or not tr.get("unit") or not tr.get("levels"):
            errors.append(f"{where} params.tiers needs measure, unit and levels")
            return
        last = -1
        for lv in tr["levels"]:
            if lv.get("tier") not in TIERS:
                errors.append(f"{where} params.tiers tier '{lv.get('tier')}' is not in data/tiers.json")
                continue
            i = TIERS.index(lv["tier"])
            if i < last:
                errors.append(f"{where} params.tiers levels must go from easiest to hardest")
            last = i


def collect_images(folder, e, where, errors):
    img_dir = folder / "images"
    listed = {}
    for item in e.get("images", []):
        if not isinstance(item, dict) or not item.get("file"):
            errors.append(f"{where} each images item needs a 'file'")
            continue
        listed[item["file"]] = item.get("description", "")
    found = sorted(p for p in img_dir.glob("*") if p.suffix.lower() in IMAGE_EXT) if img_dir.is_dir() else []
    names = {p.name for p in found}
    for name in listed:
        if name not in names:
            errors.append(f"{where} images lists '{name}' but images/{name} does not exist")
    out = []
    for p in found:
        desc = listed.get(p.name, "").strip()
        sidecar = p.with_suffix(".txt")
        if not desc and sidecar.exists():
            desc = sidecar.read_text(encoding="utf-8").strip()
        if not desc:
            errors.append(f"{where} image {p.name} has no description (add images/{p.stem}.txt)")
        out.append({"file": p.relative_to(ROOT).as_posix(), "description": desc})
    return out


def load():
    entries, errors, seen = [], [], set()
    for cat_dir in sorted(p for p in DATA.iterdir() if p.is_dir()):
        m = FOLDER_RE.match(cat_dir.name)
        if not m:
            errors.append(f"data/{cat_dir.name}: category folders must be named NN_<category>, e.g. 03_techniques")
            continue
        order, cat = int(m.group(1)), m.group(2)
        if not (cat_dir / "README.md").exists():
            errors.append(f"data/{cat_dir.name}: missing README.md saying what belongs in it")
        for path in sorted(cat_dir.glob("*/entry.json")):
            folder = path.parent
            where = path.relative_to(ROOT).as_posix()
            try:
                e = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as err:
                errors.append(f"{where} bad JSON: {err}")
                continue
            missing = [k for k in REQUIRED if k not in e]
            if missing:
                errors.append(f"{where} missing {missing}")
                continue
            extra = [k for k in e if k not in ALLOWED]
            if extra:
                errors.append(f"{where} unknown fields {extra}")
            expected = f"{cat}.{folder.name}"
            if not ID_RE.match(e["id"]) or e["id"] != expected:
                errors.append(f"{where} id '{e['id']}' must be '{expected}'")
            if e["category"] != cat:
                errors.append(f"{where} category '{e['category']}' must be '{cat}'")
            if e["id"] in seen:
                errors.append(f"{where} duplicate id {e['id']}")
            seen.add(e["id"])
            for k in ("aliases", "tags", "qa"):
                if not isinstance(e[k], list):
                    errors.append(f"{where} {k} must be a list")
            if not e["qa"] or any(not q.get("q") or not q.get("a") for q in e["qa"]):
                errors.append(f"{where} qa needs at least one {{q, a}} pair")
            d = e.get("difficulty")
            if d is not None and not (isinstance(d, int) and 1 <= d <= 10):
                errors.append(f"{where} difficulty must be 1-10")
            check_sections(e["sections"], where, errors)
            if "params" in e:
                check_params(e["params"], where, errors)
            for key in e.get("physics", []):
                if key.startswith("_") or key not in PHYSICS:
                    errors.append(f"{where} physics key '{key}' is not in data/physics.json")
            e["images"] = collect_images(folder, e, where, errors)
            e["_order"] = order
            entries.append(e)
    names = {}
    for e in entries:
        for field in ("related", "requires", "counters"):
            for r in e.get(field, []):
                if r not in seen:
                    errors.append(f"{e['id']}: {field} id '{r}' does not exist")
                elif r == e["id"]:
                    errors.append(f"{e['id']}: {field} lists itself")
        for n in [e["name"]] + e["aliases"]:
            other = names.setdefault(n.lower(), e["id"])
            if other != e["id"]:
                errors.append(f"{e['id']}: name/alias '{n}' is also used by {other}; merge them into one entry")
    by_id = {e["id"]: e for e in entries}
    for e in entries:
        for c in e.get("counters", []):
            if c in by_id and by_id[c]["category"] not in ("foundations", "obstacles"):
                errors.append(f"{e['id']}: counters '{c}' must be a special part (foundations) or an obstacle")
    for e in entries:
        e["countered_by"] = sorted(x["id"] for x in entries if e["id"] in x.get("counters", []))
    return entries, errors


def fmt(v, unit=""):
    return f"{v} {unit}".strip()


def as_text(e, names=None):
    """Flatten an entry's sections into readable training text."""
    parts = [f"{e['name']}: {e['summary']}"]
    for k in SECTIONS:
        v = e["sections"].get(k)
        if not v:
            continue
        if k == "inputs":
            body = "\n".join(f"- {p.upper() if p == 'pc' else p.capitalize()}: {v[p]}" for p in INPUT_KEYS if p in v)
        elif k == "failures":
            body = "\n".join(f"- {x}" for x in v)
        elif k == "variants":
            body = "\n".join(f"- {x['setup']}: {x['description']}" for x in v)
        else:
            body = v
        parts.append(f"## {TITLES[k]}\n{body}")
    pr = e.get("params", {})
    if pr.get("values"):
        parts.append("## Numbers\n" + "\n".join(
            f"- {v['name']}: {fmt(v['value'], v.get('unit', ''))}" + (f" ({v['note']})" if v.get("note") else "") for v in pr["values"]))
    if pr.get("tiers"):
        tr = pr["tiers"]
        parts.append(f"## {tr['measure'].capitalize()} by difficulty ({tr['unit']})\n" + "\n".join(
            f"- {lv['tier']}: {lv['value']}" for lv in tr["levels"]) + (f"\n{tr['note']}" if tr.get("note") else ""))
    if e.get("physics"):
        parts.append("## Default physics it depends on\n" + "\n".join(
            f"- {PHYSICS[k]['description']}: {fmt(PHYSICS[k]['value'], PHYSICS[k]['unit'])}" for k in e["physics"]))
    names = names or {}
    for field, title in (("requires", "Learn first"), ("counters", "Gets past"), ("countered_by", "Beaten with")):
        if e.get(field):
            parts.append(f"## {title}\n" + ", ".join(names.get(x, x) for x in e[field]))
    if e.get("steps"):
        parts.append("## Steps\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(e["steps"], 1)))
    if e.get("notes"):
        parts.append(f"## Notes\n{e['notes']}")
    return "\n\n".join(parts)


def write_spacing_table(entries):
    """dist/spacing_by_tier.md: one row per tier, one column per obstacle measure (for builders and for the AI)."""
    cols = [e for e in entries if e.get("params", {}).get("tiers")]
    lines = ["# Obstacle spacing by difficulty tier", "",
             "Generated by scripts/build.py from each entry's params.tiers. Default physics (WalkSpeed 16, JumpHeight 7.2, gravity 196.2). Community estimates: ratings vary by about one tier between players.", ""]
    if cols:
        lines.append("| Tier | " + " | ".join(f"{e['name']}: {e['params']['tiers']['measure']} ({e['params']['tiers']['unit']})" for e in cols) + " |")
        lines.append("|---" * (len(cols) + 1) + "|")
        for tier in TIERS:
            row = [next((str(lv["value"]) for lv in e["params"]["tiers"]["levels"] if lv["tier"] == tier), "") for e in cols]
            if any(row):
                lines.append(f"| {tier} | " + " | ".join(row) + " |")
        lines.append("")
        for e in cols:
            if e["params"]["tiers"].get("note"):
                lines.append(f"- {e['name']}: {e['params']['tiers']['note']}")
    (DIST / "spacing_by_tier.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main():
    entries, errors = load()
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    entries.sort(key=lambda e: (e.pop("_order"), e["id"]))
    names = {e["id"]: e["name"] for e in entries}
    DIST.mkdir(exist_ok=True)
    pairs = images = 0
    with open(DIST / "obby_knowledge.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            f.write(json.dumps({**e, "text": as_text(e, names)}, ensure_ascii=False) + "\n")
    with open(DIST / "obby_qa.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            convs = [(q["q"], q["a"]) for q in e["qa"]]
            convs.append((f"Explain {e['name']} in Roblox obbies.", as_text(e, names)))
            for q, a in convs:
                row = {"id": e["id"], "category": e["category"], "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": q},
                    {"role": "assistant", "content": a},
                ]}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                pairs += 1
    with open(DIST / "obby_images.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            for img in e["images"]:
                row = {"id": e["id"], "category": e["category"], "name": e["name"],
                       "image": img["file"], "description": img["description"], "summary": e["summary"],
                       "recognize": e["sections"].get("recognize", "")}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                images += 1
    write_spacing_table(entries)
    cats = []
    for e in entries:
        if e["category"] not in cats:
            cats.append(e["category"])
    print(f"OK: {len(entries)} entries, {pairs} chat rows, {images} images, categories: {', '.join(cats)}")


if __name__ == "__main__":
    main()
