"""Validate every data/<category>/<slug>/entry.json (plus its images) and build dist/ training files.

Layout per entry:
    data/<category>/<slug>/entry.json        the entry (see schema/entry.schema.json)
    data/<category>/<slug>/images/foo.png    an image
    data/<category>/<slug>/images/foo.txt    its description (same name, .txt)

An image can also be described in entry.json under "images": [{"file": "foo.png", "description": "..."}].
Every image needs a description, from either place.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DIST = ROOT / "dist"
REQUIRED = ["id", "category", "name", "aliases", "summary", "details", "tags", "qa"]
LISTS = ["aliases", "tags", "qa"]
ID_RE = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
SYSTEM = "You are an expert on Roblox obbies: jumps, glitches, mechanics and building."


def collect_images(folder, e, where, errors):
    """Merge images listed in entry.json with images found in the images/ folder."""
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
        for stray in cat_dir.glob("*.jsonl"):
            errors.append(f"{stray.relative_to(ROOT)}: entries now live in <category>/<slug>/entry.json")
        for path in sorted(cat_dir.glob("*/entry.json")):
            folder, cat = path.parent, cat_dir.name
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
            expected = f"{cat}.{folder.name}"
            if not ID_RE.match(e["id"]) or e["id"] != expected:
                errors.append(f"{where} id '{e['id']}' must be '{expected}' (category.folder)")
            if e["category"] != cat:
                errors.append(f"{where} category '{e['category']}' != folder '{cat}'")
            if e["id"] in seen:
                errors.append(f"{where} duplicate id {e['id']}")
            seen.add(e["id"])
            for k in LISTS:
                if not isinstance(e[k], list):
                    errors.append(f"{where} {k} must be a list")
            if not e["qa"] or any(not q.get("q") or not q.get("a") for q in e["qa"]):
                errors.append(f"{where} qa needs at least one {{q, a}} pair")
            d = e.get("difficulty")
            if d is not None and not (isinstance(d, int) and 1 <= d <= 10):
                errors.append(f"{where} difficulty must be 1-10")
            e["images"] = collect_images(folder, e, where, errors)
            entries.append(e)
    for e in entries:
        for r in e.get("related", []):
            if r not in seen:
                errors.append(f"{e['id']}: related id '{r}' does not exist")
            elif r == e["id"]:
                errors.append(f"{e['id']}: related lists itself")
    return entries, errors


def main():
    entries, errors = load()
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    DIST.mkdir(exist_ok=True)
    with open(DIST / "obby_knowledge.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    pairs = 0
    with open(DIST / "obby_qa.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            for qa in e["qa"]:
                row = {"id": e["id"], "category": e["category"], "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": qa["q"]},
                    {"role": "assistant", "content": qa["a"]},
                ]}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                pairs += 1
    images = 0
    with open(DIST / "obby_images.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in entries:
            for img in e["images"]:
                row = {"id": e["id"], "category": e["category"], "name": e["name"],
                       "image": img["file"], "description": img["description"], "summary": e["summary"]}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                images += 1
    cats = sorted({e["category"] for e in entries})
    print(f"OK: {len(entries)} entries, {pairs} QA pairs, {images} images, categories: {', '.join(cats)}")


if __name__ == "__main__":
    main()
