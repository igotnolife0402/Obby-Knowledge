"""Validate every entry and build the dist/ training files.

Layout:
    data/<NN>_<category>/README.md             what belongs in the category
    data/<NN>_<category>/<slug>/entry.json     the entry (see schema/entry.schema.json)
    data/<NN>_<category>/<slug>/images/x.png   an image
    data/<NN>_<category>/<slug>/images/x.txt   its description (same name, .txt)

    data/physics.json                          default physics numbers entries point to
    data/tiers.json                            ordered difficulty tier names for params.tiers
    data/measured.json                         numbers measured in Roblox Studio by the bot

    practice/stages/<split>/<id>.json          generated practice stages (practice/generate_stages.py),
                                               with Studio-verified solutions (practice/import_studio.py)
    practice/runs/<split>/<id>__<rig>.jsonl    recorded Studio bot runs, successes and labelled failures
    practice/sim_data/sim_stages.jsonl.gz      about 2000 simulator-solved stages with labelled failures
                                               (practice/sim_practice.py) -> dist/obby_sim_practice.jsonl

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


PART_KINDS = {"safe", "wall", "kill", "goal"}


def side(v, pos, neg):
    return f"{abs(v):g} studs {pos if v >= 0 else neg}"


def describe_stage(s, names):
    """Plain-language layout of a practice stage, from the start platform's point of view."""
    st = next(p for p in s["parts"] if p.get("name") == "start")
    (ssx, _, ssz), (spx, _, _) = st["size"], st["position"]
    x, _, z = s["spawn"]
    lines = [f"Layout in studs. Forward is the direction you face; 0 forward is the front edge of your start platform, and sideways 0 is the centre line (negative = left). "
             f"Default physics: WalkSpeed {s['physics']['walk_speed']}, JumpHeight {s['physics']['jump_height']}, gravity {s['physics']['gravity']}.",
             f"- your start platform: {ssx:g} wide, {ssz:g} long, spanning {spx - ssx / 2:g} to {spx + ssx / 2:g} sideways; you stand at sideways {x:g}, {abs(z):g} studs behind its front edge."]
    for p in s["parts"]:
        if p.get("name") == "start":
            continue
        (sx, sy, sz), (px, py, pz) = p["size"], p["position"]
        near, far, top, left, right = pz - sz / 2, pz + sz / 2, py + sy / 2 - 1, px - sx / 2, px + sx / 2
        what = {"goal": "the landing (goal)", "kill": "a kill brick", "wall": "a solid part", "safe": "a safe part"}[p["kind"]]
        label = f" ({p['name']})" if p.get("name") else ""
        where = f"it runs from {near:g} to {far:g} forward"
        h = "level with your platform" if abs(top) < 1e-6 else side(top, "above", "below") + " your platform's top"
        lines.append(f"- {what}{label}: {sx:g} wide, {sy:g} tall, {sz:g} long; {where} and {left:g} to {right:g} sideways; its top is {h}.")
    return "\n".join(lines)


def deg(a):
    import math
    d = round(math.degrees(a))
    return "straight forward" if d == 0 else f"{abs(d)} degrees to the {'right' if d > 0 else 'left'} of forward"


def describe_solution(s, rig, sol):
    if not sol.get("solved"):
        return f"{rig}: the Studio bot found no inputs that clear it with default physics ({sol.get('attempts_searched')} attempts searched). It may be impossible without a technique the bot does not use."
    c = sol["controller"]
    rate = sol.get("success_rate_with_small_errors")
    parts = [f"{rig} (verified in Roblox Studio by the bot):",
             f"start {c['dx']:+.2f} studs sideways from the usual spot and hold {deg(c['a0'])};"]
    if s.get("jump") is False:
        parts.append("never jump, just keep walking.")
    else:
        parts.append(f"jump when your body's centre is {side(round(c['off'], 2), 'past', 'before')} the edge;")
        parts.append(f"in the air hold {deg(c['a1'])} for {c['t1']:.2f} s, then {deg(c['a2'])} for {c['t2']:.2f} s, then {deg(c['a3'])} until you land.")
    if rate is not None:
        parts.append(f"With small random timing and steering errors this still cleared {round(rate * 100)}% of 20 replays.")
    if not sol.get("replay_cleared", True):
        parts.append("The exact replay itself failed once, so this solution is fragile.")
    return " ".join(parts)


def build_practice(names, errors):
    root = ROOT / "practice" / "stages"
    stages = []
    for p in sorted(root.glob("*/*.json")) if root.exists() else []:
        s = json.loads(p.read_text(encoding="utf-8"))
        where = f"practice/stages/{p.parent.name}/{p.name}:"
        if s.get("split") != p.parent.name:
            errors.append(f"{where} split must match its folder")
        if s.get("obstacle") not in names:
            errors.append(f"{where} obstacle '{s.get('obstacle')}' is not an entry id")
        if not any(q.get("kind") == "goal" for q in s.get("parts", [])):
            errors.append(f"{where} needs one goal part")
        for q in s.get("parts", []):
            if q.get("kind") not in PART_KINDS:
                errors.append(f"{where} part kind '{q.get('kind')}' (allowed: {', '.join(sorted(PART_KINDS))})")
        stages.append(s)
    return stages


def write_practice(stages, names):
    rows = 0
    with open(DIST / "obby_practice.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for s in stages:
            if s["split"] != "train":
                continue
            q = f"How do I clear this {names[s['obstacle']].lower()} stage?\n" + describe_stage(s, names)
            a = ["Plan:"] + [f"{i}. {x}" for i, x in enumerate(s["plan"], 1)]
            for rig, sol in sorted(s.get("solution", {}).items()):
                a.append(describe_solution(s, rig, sol))
            if s.get("tier"):
                a.append(f"Difficulty: about {s['tier']['name']} ({s['tier']['method']}).")
            row = {"id": f"practice.{s['id']}", "obstacle": s["obstacle"], "messages": [
                {"role": "system", "content": SYSTEM}, {"role": "user", "content": q},
                {"role": "assistant", "content": "\n".join(a)}]}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows += 1
    return rows


def describe_attempt(s, c):
    """The controller settings of one attempt, in player terms."""
    parts = [f"start {c['dx']:+.2f} studs sideways from the usual spot and hold {deg(c['a0'])};"]
    if s.get("jump") is False:
        parts.append("never jump, just keep walking.")
    else:
        parts.append(f"jump when your body's centre is {side(round(c['off'], 2), 'past', 'before')} the edge;")
        parts.append(f"in the air hold {deg(c['a1'])} for {c['t1']:.2f} s, then {deg(c['a2'])} for {c['t2']:.2f} s, then {deg(c['a3'])} until you land.")
    return " ".join(parts)


FIXES = {
    "touched a kill brick": "Take off so you are at the top of your jump as you pass over the kill brick; for a tall one, jump a little earlier and keep holding forward.",
    "did not reach the goal in time (stuck against a wall or a ledge)": "You got stuck on a solid part. Around a wall, steer further out past its end before you turn in; at a ledge, jump closer so your legs reach its top.",
    "never jumped": "Press jump before your platform ends.",
    "jumped too late: walked off the edge before the jump started": "Jump earlier. Your body can only be about 1.9 studs past the edge (R15) when you press jump; after that you are already falling and the jump does nothing.",
    "jumped too early: took off well before the edge": "Jump later, right at the edge, so the whole jump is spent over the gap.",
    "overshot the landing": "You flew past it. Jump a little earlier or steer less straight at it near the end, so you come down on the platform instead of beyond it.",
    "fell short of the landing": "You did not travel far enough. Jump as close to the edge as you can and hold toward the landing for the whole jump.",
    "steered off to the side of the landing": "Your direction was off. Line up with the landing before you jump and steer toward its middle.",
    "too low: reached the landing below its top and slid off its side": "You arrived below the landing's top. Jump closer to it so you are still high enough when you reach it.",
    "touched the landing but slipped off its edge": "You only clipped its edge. Aim for the middle of the landing.",
}


def write_sim_practice(names):
    """Chat rows from the simulator stage set (practice/sim_data): solve, diagnose a failure, honest no-solution."""
    import gzip
    path = ROOT / "practice" / "sim_data" / "sim_stages.jsonl.gz"
    if not path.exists():
        return 0
    note = "(Simulated with practice/sim.py, R15, default physics; the simulator agrees with Roblox Studio on about 85% of recorded runs.)"
    rows = 0
    with gzip.open(path, "rt", encoding="utf-8") as src, open(DIST / "obby_sim_practice.jsonl", "w", encoding="utf-8", newline="\n") as f:
        def emit(kind, s, q, a):
            nonlocal rows
            f.write(json.dumps({"id": f"sim.{s['id']}.{kind}", "obstacle": s["obstacle"], "kind": kind, "messages": [
                {"role": "system", "content": SYSTEM}, {"role": "user", "content": q},
                {"role": "assistant", "content": a}]}, ensure_ascii=False) + "\n")
            rows += 1
        for line in src:
            rec = json.loads(line)
            s, sol = rec["stage"], rec["solution"]
            obstacle = names[s["obstacle"]].lower()
            layout = describe_stage(s, names)
            if sol["solved"]:
                a = ["Plan:"] + [f"{i}. {x}" for i, x in enumerate(s["plan"], 1)]
                a.append("Exact inputs that clear it: " + describe_attempt(s, sol["controller"]))
                a.append(f"It takes about {sol['time']:.1f} s. With small random timing and steering errors it still clears "
                         f"{round(sol['success_rate_with_small_errors'] * 100)}% of the time, and {round(sol['clear_share_of_random_attempts'] * 100)}% "
                         f"of random attempts cleared it, so it is {'forgiving' if sol['success_rate_with_small_errors'] >= 0.8 else 'tight: small mistakes fail it' if sol['success_rate_with_small_errors'] >= 0.4 else 'very tight: it needs near-perfect inputs'}.")
                if s.get("tier"):
                    a.append(f"Difficulty: about {s['tier']['name']} ({s['tier']['method']}).")
                a.append(note)
                emit("solve", s, f"How do I clear this {obstacle} stage?\n" + layout, "\n".join(a))
            else:
                emit("unsolved", s, f"Can this {obstacle} stage be cleared with default physics?\n" + layout,
                     f"No inputs were found that clear it in {rec['attempts_searched']} simulated attempts, so it is probably beyond "
                     "what a default character can do with a plain jump. Check the limits: a flat long jump reaches about 10 to 12 studs, "
                     "a jump up about 9 studs, a wrap about 8 studs. Also note the simulated player always holds a direction and never lets go of "
                     "forward, so stages that need you to stop moving mid-air (like long drops onto short platforms) may still be possible for a real player. " + note)
            for r in rec["runs"]:
                if r["kind"] != "failure":
                    continue
                q = (f"I keep failing this {obstacle} stage.\n" + layout + "\nWhat I did: " + describe_attempt(s, r["controller"])
                     + f"\nWhat happened: {'I touched the kill brick' if r['result'] == 'died_kill' else 'I ran out of time' if r['result'] == 'timeout' else 'I fell'}. What went wrong?")
                a = [f"What went wrong: {r['cause']}.", FIXES.get(r["cause"], "")]
                if sol["solved"]:
                    c, sc = r["controller"], sol["controller"]
                    if s.get("jump") is not False and abs(c["off"] - sc["off"]) >= 0.3:
                        a.append(f"Your takeoff was {abs(c['off'] - sc['off']):.1f} studs {'later' if c['off'] > sc['off'] else 'earlier'} than one that works.")
                    a.append("Inputs that clear it: " + describe_attempt(s, sc))
                else:
                    a.append("No clearing inputs were found for this stage in the simulator, so it may not be possible with a plain jump.")
                a.append(note)
                emit("diagnose", s, q, " ".join(x for x in a if x))
    return rows


def main():
    entries, errors = load()
    practice = build_practice({e["id"]: e["name"] for e in entries}, errors)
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
    prows = write_practice(practice, names)
    srows = write_sim_practice(names)
    cats = []
    for e in entries:
        if e["category"] not in cats:
            cats.append(e["category"])
    print(f"OK: {len(entries)} entries, {pairs} chat rows, {images} images, {len(practice)} practice stages ({prows} train rows), {srows} simulated practice rows, categories: {', '.join(cats)}")


if __name__ == "__main__":
    main()
