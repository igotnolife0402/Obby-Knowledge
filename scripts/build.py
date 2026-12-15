"""Validate every data/<category>/*.jsonl entry and build dist/ training files."""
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
SYSTEM = "You are an expert on Roblox obbies: jumps, glitches, mechanics and building."


def load():
    entries, errors, seen = [], [], set()
    for path in sorted(DATA.glob("*/*.jsonl")):
        folder = path.parent.name
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            where = f"{path.relative_to(ROOT)}:{n}"
            try:
                e = json.loads(line)
            except json.JSONDecodeError as err:
                errors.append(f"{where} bad JSON: {err}")
                continue
            missing = [k for k in REQUIRED if k not in e]
            if missing:
                errors.append(f"{where} missing {missing}")
                continue
            if not ID_RE.match(e["id"]) or not e["id"].startswith(folder + "."):
                errors.append(f"{where} id '{e['id']}' must be '{folder}.<slug>'")
            if e["category"] != folder:
                errors.append(f"{where} category '{e['category']}' != folder '{folder}'")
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
            entries.append(e)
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
    cats = sorted({e["category"] for e in entries})
    print(f"OK: {len(entries)} entries, {pairs} QA pairs, categories: {', '.join(cats)}")


if __name__ == "__main__":
    main()
