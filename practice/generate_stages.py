"""Generate practice stages for each obstacle, split into a training set and a held-out test set.

Every stage is one obstacle built from plain parts, described in stage coordinates:
    - the start platform's front edge is z = 0 and forward is +z;
    - the start platform's top is y = 1 (parts are 2 studs tall, centred on y = 0);
    - x is sideways (+x is to the right when facing +z).

Each stage carries:
    parts      every part: size, position (centre), kind (safe, wall, kill, goal)
    spawn      where the character's feet start
    search     bounds for the bot controller used to solve it in Roblox Studio (studio/bot_bench.lua)
    plan       the human-readable plan for clearing it
    tier       a community difficulty estimate where params.tiers in the obstacle entry gives one

The solution (exact inputs, success rate) is added later by practice/import_studio.py from real
Roblox Studio bot runs; a stage without a solution has not been verified.

Train and test use different parameter values (test values sit between the train values), so the
test set measures whether an AI generalises instead of memorising.

Usage: python -I practice/generate_stages.py
"""
import json
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "practice" / "stages"
TIERS = json.loads((ROOT / "data" / "tiers.json").read_text(encoding="utf-8"))["tiers"]

STRAIGHT = {"dx": [-0.6, 0.6], "off": [-0.5, 2.0], "a0": [-0.08, 0.08], "a1": [-0.12, 0.12], "t1": [0.0, 0.4],
            "a2": [-0.12, 0.12], "t2": [0.0, 0.4], "a3": [-0.12, 0.12]}
WRAP = {"dx": [-0.85, 0.85], "off": [0.0, 2.5], "a0": [-0.3, 0.8], "a1": [-0.2, 1.6], "t1": [0.0, 0.45],
        "a2": [0.6, 2.6], "t2": [0.0, 0.5], "a3": [1.5, 3.4]}


def part(size, pos, kind="safe", name=None):
    d = {"size": [round(v, 3) for v in size], "position": [round(v, 3) for v in pos], "kind": kind}
    if name:
        d["name"] = name
    return d


def start_platform(width=8, length=12):
    return part((width, 2, length), (0, 0, -length / 2), name="start")


def first_number(text):
    m = re.search(r"\d+(\.\d+)?", str(text))
    return float(m.group()) if m else None


def tier_lookup(obstacle_slug, value):
    """Hardest tier whose listed value (first number, source 1) is <= value."""
    entry = json.loads((ROOT / "data" / "02_obstacles" / obstacle_slug / "entry.json").read_text(encoding="utf-8"))
    levels = entry.get("params", {}).get("tiers", {}).get("levels", [])
    best = None
    for lv in levels:
        n = first_number(lv["value"])
        if n is not None and n <= value + 1e-9:
            best = lv["tier"]
    return best


def stage(sid, obstacle, params, parts, spawn, search, plan, timeout=3.0, jump=True, tier=None):
    s = {"id": sid, "obstacle": obstacle, "params": params, "parts": parts, "spawn": spawn,
         "physics": {"walk_speed": 16, "jump_height": 7.2, "gravity": 196.2},
         "search": search, "timeout": timeout, "plan": plan}
    if not jump:
        s["jump"] = False
    if tier:
        s["tier"] = {"name": tier, "method": "community estimate from the obstacle entry's params.tiers (source 1); ratings vary by about one tier"}
    return s


def long_jump(gap):
    parts = [start_platform(), part((8, 2, 8), (0, 0, gap + 4), "goal", "landing")]
    plan = ["Face the landing platform straight on", "Hold forward from a few studs back to reach full speed",
            "Jump at the very edge (your body can be up to about 1.8 studs past it and still jump)",
            "Keep holding forward until you land"]
    return stage(f"long_jump_{gap:g}", "obstacles.long_jump", {"gap": gap, "unit": "studs edge to edge"},
                 parts, [0, 1, -8], STRAIGHT, plan, tier=tier_lookup("long_jump", gap))


def jump_up(height, gap=2):
    parts = [start_platform(), part((8, height + 2, 8), (0, height / 2, gap + 4), "goal", "ledge")]
    plan = ["Walk toward the ledge", "Jump just before the edge or while touching the ledge",
            "Hold forward so your legs catch the top and you are carried up"]
    return stage(f"jump_up_{height:g}", "obstacles.jump_up", {"rise": height, "gap": gap, "unit": "studs"},
                 parts, [0, 1, -6], {**STRAIGHT, "off": [-2.0, 2.0]}, plan)


def jump_down(drop, gap):
    parts = [start_platform(), part((8, 2, 8), (0, -drop, gap + 4), "goal", "landing")]
    plan = ["Hold forward and jump at the edge", "You fall for longer, so you travel further than on a flat jump",
            "Stop holding forward early if the landing is small, so you do not overshoot"]
    return stage(f"jump_down_{drop:g}_{gap:g}", "obstacles.jump_down", {"drop": drop, "gap": gap, "unit": "studs"},
                 parts, [0, 1, -8], STRAIGHT, plan, timeout=4.0)


def wraparound(w, stickout=0.0):
    # wall x in [0, w], z from -20 to stickout; start platform x in [-6, 0], z in [-6, 0]; landing x in [w, w + 6]
    parts = [part((6, 2, 6), (-3, 0, -3), name="start"),
             part((w, 24, 20 + stickout), (w / 2, 11, (-20 + stickout) / 2), "wall", "wall"),
             part((6, 2, 6), (w + 3, 0, -3), "goal", "landing")]
    if stickout:
        plan = ["Stand at the start platform's corner next to the wall", "Run along the wall toward the edge",
                f"Jump at the edge and keep going forward until your body is past the wall's end ({stickout:g} studs beyond the edge)",
                "Then turn hard around the end of the wall", "Steer back onto the landing behind the wall"]
        return stage(f"stickout_{stickout:g}", "obstacles.stickout", {"stickout": stickout, "wall": w, "unit": "studs"},
                     parts, [-1.15, 1, -5], WRAP, plan, tier=tier_lookup("stickout", stickout))
    plan = ["Stand at the corner next to the wall", "Run along the wall toward the edge", "Jump at the edge",
            "Steer out past the end of the wall, then curve around it", "Aim back in onto the landing behind the wall"]
    return stage(f"wraparound_{w:g}", "obstacles.wraparound", {"wall_thickness": w, "unit": "studs"},
                 parts, [-1.15, 1, -5], WRAP, plan, tier=tier_lookup("wraparound", w))


def headhitter(clearance, gap=6):
    parts = [start_platform(), part((8, 2, 8), (0, 0, gap + 4), "goal", "landing"),
             part((8, 1, gap + 6), (0, 1 + clearance + 0.5, gap / 2), "wall", "ceiling")]
    plan = ["Notice the ceiling: your jump will hit it and stop rising", "Jump at the very edge so the lower arc still reaches",
            "Hold forward the whole time; hitting the ceiling does not stop forward movement"]
    return stage(f"headhitter_{clearance:g}", "obstacles.headhitter", {"ceiling_clearance": clearance, "gap": gap, "unit": "studs above the floor"},
                 parts, [0, 1, -8], STRAIGHT, plan)


def precision(size, gap):
    parts = [start_platform(), part((size, 2, size), (0, 0, gap + size / 2), "goal", "landing")]
    plan = ["Line up exactly with the small platform", "Jump from the edge", "Release forward before you land so you do not slide off"]
    return stage(f"precision_{size:g}_{gap:g}", "obstacles.precision_jump", {"landing_size": size, "gap": gap, "unit": "studs"},
                 parts, [0, 1, -8], {**STRAIGHT, "a3": [-0.12, 0.12]}, plan)


def tightrope(width, length=20):
    parts = [start_platform(), part((width, 2, length), (0, 0, length / 2), name="beam"),
             part((8, 2, 8), (0, 0, length + 4), "goal", "landing")]
    plan = ["Line up straight with the beam", "Walk forward without turning", "Do not jump; landing on a thin beam is harder than walking it"]
    return stage(f"tightrope_{width:g}", "obstacles.tightrope", {"beam_width": width, "length": length, "unit": "studs"},
                 parts, [0, 1, -6], {**STRAIGHT, "dx": [-0.2, 0.2], "a0": [-0.03, 0.03]}, plan, timeout=3.5, jump=False)


def hurdle(height):
    parts = [start_platform(), part((8, 2, 7), (0, 0, 3.5), name="floor"),
             part((8, height, 1), (0, 1 + height / 2, 3.5), "kill", "kill brick"),
             part((8, 2, 8), (0, 0, 11), "goal", "landing")]
    plan = ["Hold forward toward the kill brick", f"Jump about {max(0.5, 3 - height / 2):g} studs before it so you are high when you pass over",
            "Keep holding forward and land past it"]
    return stage(f"hurdle_{height:g}", "obstacles.hurdle_jump", {"kill_brick_height": height, "unit": "studs"},
                 parts, [0, 1, -6], {**STRAIGHT, "off": [-1.0, 3.0]}, plan)


def corner(dx, gap):
    parts = [start_platform(), part((6, 2, 6), (dx, 0, gap + 3), "goal", "landing")]
    a = math.atan2(dx, gap + 3)
    plan = ["Face the landing diagonally", "Run toward the corner of your platform nearest the landing", "Jump at the corner and hold toward the landing"]
    return stage(f"corner_{dx:g}_{gap:g}", "obstacles.corner_jump", {"side_offset": dx, "gap": gap, "unit": "studs"},
                 parts, [0, 1, -6], {**STRAIGHT, "dx": [0, 3.5], "a0": [0, a + 0.3], "a1": [a - 0.4, a + 0.4],
                                      "a2": [a - 0.4, a + 0.4], "a3": [a - 0.4, a + 0.4]}, plan)


def frange(a, b, step):
    v, out = a, []
    while v <= b + 1e-9:
        out.append(round(v, 3))
        v += step
    return out


def build():
    train = ([long_jump(g) for g in frange(6, 12, 1)] + [jump_up(h) for h in frange(4, 9, 1)]
             + [jump_down(d, g) for d in (5, 10, 20) for g in (6, 9)]
             + [wraparound(w) for w in frange(2, 8, 1)] + [wraparound(1, s) for s in frange(0.5, 3, 0.5)]
             + [headhitter(c) for c in (6, 7, 8, 9)] + [precision(s, g) for s in (1, 2, 3) for g in (6, 8)]
             + [tightrope(w) for w in (0.5, 1, 1.5, 2)] + [hurdle(h) for h in (1, 3, 5)]
             + [corner(x, g) for x, g in ((4, 4), (6, 5), (8, 4))])
    test = ([long_jump(g) for g in frange(6.5, 11.5, 1)] + [jump_up(h) for h in (4.5, 6.5, 8.5)]
            + [jump_down(15, 7.5)] + [wraparound(w) for w in frange(2.5, 7.5, 1)]
            + [wraparound(1, s) for s in (0.75, 1.75, 2.75)] + [headhitter(c) for c in (6.5, 7.5)]
            + [precision(1.5, 7)] + [tightrope(w) for w in (0.75, 1.25)] + [hurdle(h) for h in (2, 4)]
            + [corner(5, 4.5)])
    for split, stages in (("train", train), ("test", test)):
        d = OUT / split
        d.mkdir(parents=True, exist_ok=True)
        keep = set()
        for s in stages:
            s["split"] = split
            p = d / f"{s['id']}.json"
            keep.add(p.name)
            old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
            if "solution" in old:
                s["solution"] = old["solution"]
            p.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        for p in d.glob("*.json"):
            if p.name not in keep:
                p.unlink()
    print(f"{len(train)} train stages, {len(test)} test stages")


if __name__ == "__main__":
    build()
