"""Validate every entry and build the dist/ training files.

Layout:
    data/<NN>_<category>/README.md             what belongs in the category
    data/<NN>_<category>/<slug>/entry.json     the entry (see schema/entry.schema.json)
    data/<NN>_<category>/<slug>/images/x.png   an image
    data/<NN>_<category>/<slug>/images/x.txt   its description (same name, .txt)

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
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
SYSTEM = "You are an expert Roblox obby player. You know how every obstacle, jump, trick and mechanic works and how to complete it."
TITLES = {
    "recognize": "How to recognise it", "how_it_works": "How it works", "when_to_use": "When to use it",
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
            e["images"] = collect_images(folder, e, where, errors)
            e["_order"] = order
            entries.append(e)
    names = {}
    for e in entries:
        for r in e.get("related", []):
            if r not in seen:
                errors.append(f"{e['id']}: related id '{r}' does not exist")
            elif r == e["id"]:
                errors.append(f"{e['id']}: related lists itself")
        for n in [e["name"]] + e["aliases"]:
            other = names.setdefault(n.lower(), e["id"])
            if other != e["id"]:
                errors.append(f"{e['id']}: name/alias '{n}' is also used by {other}; merge them into one entry")
    return entries, errors


def as_text(e):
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
    if e.get("steps"):
        parts.append("## Steps\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(e["steps"], 1)))
    if e.get("notes"):
        parts.append(f"## Notes\n{e['notes']}")
    return "\n\n".join(parts)


def main():
    entries, errors = load()
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    entries.sort(key=lambda e: (e.pop("_order"), e["id"]))
    DIST.mkdir(exist_ok=True)
    pairs = images = 0
    with open(DIST / "obby_knowledge.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            f.write(json.dumps({**e, "text": as_text(e)}, ensure_ascii=False) + "\n")
    with open(DIST / "obby_qa.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            convs = [(q["q"], q["a"]) for q in e["qa"]]
            convs.append((f"Explain {e['name']} in Roblox obbies.", as_text(e)))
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
    cats = []
    for e in entries:
        if e["category"] not in cats:
            cats.append(e["category"])
    print(f"OK: {len(entries)} entries, {pairs} chat rows, {images} images, categories: {', '.join(cats)}")


if __name__ == "__main__":
    main()
