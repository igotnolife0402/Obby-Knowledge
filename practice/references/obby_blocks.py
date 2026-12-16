"""Block template kit for obstacle reference videos: write an obstacle as a few block lines, with sliders.

An obstacle is one short line per part, like Kiln's block lines:

    start                                   the grey start platform (x -6..0, z -6..0, top at y 1)
    wall thick=$thick long=$long stick=$stick high=$high
    landing gap=$gap drop=$drop

Every option has a default, so "wall" alone is the classic 1-stud wall. A value written $name is a SLIDER: its value
comes from the sliders given when the stage is made, so one template makes every size without writing a new wall.
hug_wrap.py sweeps one slider from 1 upward until the run fails, so a video always goes from 1 to the maximum.

Blocks (sizes in studs, before mirroring; the run goes toward +z along the wall's -x face):
    start   w=6 d=6 color=grey mat=plastic          platform the run starts on, its front edge at z 0
    wall    thick=1 long=16 stick=0 high=14 color=dark mat=plastic
                                                    wall x 0..thick, from z -long to z stick (stick = how far it
                                                    sticks out past the platform's edge)
    landing w=6 d=6 gap=0 drop=0 color=landing mat=plastic
                                                    platform behind the wall, gap studs past it, drop studs lower
    truss   gap=0 climb=10 below=8 x=-3 color=dark
                                                    a 2 x 2 TrussPart column gap studs in front of the platform's
                                                    edge, its top climb studs above the start's top, reaching below
                                                    studs under it (lower trusses can be grabbed later in a fall)
    top     w=6 d=6 color=landing                   platform on top of the truss, just past it (the goal)
    plat    w=6 d=6 gap=0 rise=0 x=0 rep=1 zig=0 color=grey
                                                    a platform of the jump route. The first plat is the start (its
                                                    far edge at z 0, top at y 1); each next one starts gap studs past
                                                    the previous one's far edge, rise studs higher (negative = lower),
                                                    centred at x. rep=N makes N in a row; zig=Z shifts them
                                                    alternately Z studs left and right (zigzag). The last plat is the
                                                    goal. The solver runs them in order.
    hurdle  h=1 t=1 at=0 color=red                  a bar across the last plat, h studs high, t thick, its far face
                                                    at studs from that plat's far edge (0 = flush with the edge)
    squeeze w=2 high=6 color=dark                   two walls along the last plat leaving a w-stud slot down its middle
    ceiling room=1.5 back=3 fwd=4 t=1 color=dark    a slab over the last plat's far edge: its underside room studs
                                                    above a standing character's head (5 studs tall), reaching back
                                                    studs over the plat and fwd studs out over the gap (headhitter)
    part    size=x,y,z at=x,y,z kind=safe|wall|goal|kill|decor color=... mat=... name=...
                                                    any other box (kill strips, decoration)
    set     walk=24 gravity=98.1 night=1            game settings and night look for this stage

Colours are names from wrap_variants (grey, dark, stone, blue, purple, lilac, red, green, yellow, orange, landing)
or r,g,b. Lines starting with # are comments.

    python -I practice/references/obby_blocks.py                      list the templates and sliders
    python -I practice/references/obby_blocks.py wraparound thick=3   print the stage it makes
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrap_variants as WV  # noqa: E402

COLORS = {"grey": WV.GREY, "dark": WV.DARK, "stone": WV.STONE, "blue": WV.BLUE, "purple": WV.PURPLE,
          "lilac": WV.LILAC, "red": WV.RED, "green": WV.GREEN, "yellow": WV.YELLOW, "orange": WV.ORANGE,
          "landing": WV.LANDING}

# Slider defaults: a template only names the sliders it uses; anything not given takes these values.
SLIDERS = {
    # walls (wraparound, stickout)
    "thick": 1, "long": 16, "stick": 0, "high": 14,
    # gaps and height changes
    "gap": 0, "drop": 0, "rise": 0,
    # platform sizes: start platform, landing / goal platform, the small middle platforms of chains
    "start_w": 6, "start_d": 6, "land_w": 6, "land_d": 6, "step_w": 3, "step_d": 3, "count": 4, "zig": 0,
    # precision part, tightrope beam
    "size": 1, "beam_w": 1, "beam_d": 16,
    # hurdle bar
    "hurdle": 1, "hurdle_t": 1, "hurdle_at": 0,
    # ceiling (headhitter)
    "room": 1.5, "back": 3,
    # squeeze (a narrow slot between two walls)
    "squeeze": 2,
    # truss
    "climb": 10, "below": 8,
}
# what each slider means (setup_tests.py list, and titles show non-default values with these words)
SLIDER_HELP = {
    "thick": ("{:g}-stud wall", "wall thickness"), "long": ("{:g} long", "wall length along the run"),
    "stick": ("sticks out {:g}", "how far the wall sticks out past the platform edge"),
    "high": ("{:g} high", "wall height"), "gap": ("gap {:g}", "gap to the next platform (edge to edge)"),
    "drop": ("drop {:g}", "landing this much lower (walls)"), "rise": ("rise {:g}", "next platform this much higher (negative = lower)"),
    "start_w": ("start {:g} wide", "start platform width"), "start_d": ("start {:g} long", "start platform length (run-up)"),
    "land_w": ("landing {:g} wide", "landing platform width"), "land_d": ("landing {:g} long", "landing platform length"),
    "step_w": ("steps {:g} wide", "middle platforms' width"), "step_d": ("steps {:g} long", "middle platforms' length"),
    "count": ("{:g} platforms", "how many platforms in a chain"), "zig": ("zig {:g}", "zigzag: platforms shifted this far left/right"),
    "size": ("{:g}-stud part", "precision part size"), "beam_w": ("beam {:g} wide", "tightrope width"),
    "beam_d": ("beam {:g} long", "tightrope length"), "hurdle": ("{:g}-stud hurdle", "hurdle bar height"),
    "hurdle_t": ("bar {:g} thick", "hurdle bar thickness"), "hurdle_at": ("bar {:g} from edge", "hurdle bar distance from the edge"),
    "room": ("headroom {:g}", "space between the head and the ceiling"), "back": ("ceiling back {:g}", "ceiling reach back over the platform"),
    "squeeze": ("{:g}-stud slot", "squeeze: width of the slot between the two walls"),
    "climb": ("climb {:g}", "truss height above the start"), "below": ("reaching {:g} below", "truss length below the start"),
}

HOW = ("shift lock on, face the wall, hold only D, run along the wall hugging it, slant the turn at the wall's end, "
       "jump at the very end of the platform, turn the camera round the end staying as close to the wall as possible "
       "(never touching it), then land cleanly moving away from it")

HOP = {"solver": "hop_run.py", "key": "D", "shift_lock": True, "route": True,
       "about": 'A blocky R15-sized character runs the route sideways in shift lock, holding D with the camera turned 90 degrees (the fastest way to move, the body side-on to the movement), and takes it platform by platform: it walks where the platforms touch and otherwise jumps at the earliest moment that still makes the jump (at the very end of the platform only when the gap needs it). A second, see-through character runs the same course the other way (sideways vs forward) at the same time; they never touch. The movement uses the dataset simulator physics (practice/sim.py, measured in Roblox Studio: WalkSpeed 16, gravity 196.2, default jump height), rendered in Blender, not a game recording. The purple bar shows time since the run started, the character state and the held keys; the key overlay lights them.'}

# Each template: the block lines, the slider a video sweeps, and how a clip is titled and described.
# Simple moves that need no benchmarking set "sweep": False and show one clip at "value" (owner rule: show the move
# once, not many versions); obstacles with a real limit sweep from 1 to the maximum before it fails.
TEMPLATES = {
    "wraparound": {
        "blocks": "start w=$start_w d=$start_d\nwall thick=$thick long=$long stick=$stick high=$high\nlanding gap=$gap drop=$drop w=$land_w d=$land_d",
        "slide": "thick",
        "title": "Tight wrap: {thick:g}-stud wall",
        "what": "A {thick:g}-stud thick wall wrapped as tight as possible on a level landing: " + HOW + ".",
    },
    "long_jump": {
        "blocks": "plat w=$start_w d=$start_d\nplat gap=$gap rise=$rise w=$land_w d=$land_d",
        "slide": "gap",
        "title": "Long jump: {gap:g}-stud gap",
        "what": "A {gap:g}-stud gap between two platforms at the same height: run holding D sideways and jump at the very end of the platform for the most distance.",
    },
    "jump_up": {
        "blocks": "plat w=$start_w d=$start_d\nplat gap=$gap rise=$rise w=$land_w d=$land_d", "defaults": {"gap": 2},
        "slide": "rise",
        "title": "Jump up: {rise:g} stud{s} higher",
        "what": "A platform {rise:g} studs higher than the start, 2 studs away: jump at the end of the platform so the feet clear its top (or are close enough to be carried up its edge).",
    },
    "jump_down": {
        "blocks": "plat w=$start_w d=$start_d\nplat gap=$gap rise=$rise w=$land_w d=$land_d", "defaults": {"gap": 3, "rise": -8},
        "slide": "gap", "sweep": False, "value": 3,
        "title": "Jump down: 8 studs lower",
        "what": "A platform 8 studs lower, 3 studs away: jump at the end of the platform and keep holding D; the longer fall gives more air time, so do not overshoot.",
    },
    "precision_jump": {
        "blocks": "plat w=$start_w d=$start_d\nplat gap=$gap rise=$rise w=$size d=$size",
        "slide": "gap",
        "title": "Precision jump: {gap:g}-stud gap to a {size:g}x{size:g} part",
        "what": "A {gap:g}-stud gap to a tiny {size:g} x {size:g} stud part: jump at the end of the platform and aim straight at its centre.",
    },
    "squeeze": {
        "blocks": "plat w=$start_w d=$start_d\nplat gap=0 w=8 d=$long\nsqueeze w=$squeeze high=$high\nplat gap=$gap rise=$rise w=$land_w d=$land_d",
        "defaults": {"long": 8, "high": 6},
        "slide": "squeeze",
        # a narrower slot is harder, so the sweep goes down from 3 studs until neither style fits
        "range": [3, 0.8, -0.2],
        "title": "Squeeze: {squeeze:g}-stud slot",
        "what": "Two walls leave a {squeeze:g}-stud wide slot to walk through. Sideways in shift lock the body is only 1.2 studs thick across the slot, facing forward it is 2 studs wide, so sideways fits through slots that block a forward run.",
    },
    "hurdle_jump": {
        "blocks": "plat w=$start_w d=$start_d\nhurdle h=$hurdle t=$hurdle_t at=$hurdle_at\nplat gap=$gap rise=$rise w=$land_w d=$land_d", "defaults": {"start_d": 10},
        "slide": "hurdle",
        "title": "Hurdle: {hurdle:g} stud{s} high",
        "what": "A {hurdle:g}-stud high bar at the end of the platform with the landing right behind it: jump just before the bar so the feet clear it.",
    },
    "headhitter": {
        "blocks": "plat w=$start_w d=$start_d\nceiling room=$room back=$back fwd=$gap\nplat gap=$gap rise=$rise w=$land_w d=$land_d",
        "slide": "gap",
        "title": "Headhitter: {gap:g}-stud gap",
        "what": "A {gap:g}-stud gap with a ceiling {room:g} studs above the head over the edge and the gap: the head hits it and the jump stops rising, so the jump is lower and shorter.",
    },
    "chain_jumps": {
        "blocks": "plat w=$start_w d=$start_d\nplat w=$step_w d=$step_d gap=$gap rise=$rise rep=$count zig=$zig", "defaults": {"gap": 4},
        "slide": "gap", "sweep": False, "value": 4,
        "title": "Chain jumps",
        "what": "Four small 3 x 3 platforms in a row, 4 studs apart: keep holding D sideways and jump at the end of each one without stopping.",
    },
    "zigzag_jumps": {
        "blocks": "plat w=$start_w d=$start_d\nplat w=$step_w d=$step_d gap=$gap rise=$rise rep=$count zig=$zig", "defaults": {"gap": 3, "zig": 3},
        "slide": "gap", "sweep": False, "value": 3,
        "title": "Zigzag jumps",
        "what": "Four 3 x 3 platforms alternating left and right: turn toward each next platform and jump at the end of the one you are on.",
    },
    "staircase_jumps": {
        "blocks": "plat w=$start_w d=$start_d\nplat w=$step_w d=$step_d gap=$gap rise=$rise rep=$count zig=$zig", "defaults": {"gap": 2, "step_w": 4, "step_d": 4},
        "slide": "rise",
        "title": "Staircase: 4 steps {rise:g} stud{s} higher each",
        "what": "Four 4 x 4 steps, 2 studs apart, each {rise:g} studs higher than the last: jump at the end of each step without stopping.",
    },
    "tightrope": {
        "blocks": "plat w=$start_w d=$start_d\nplat w=$beam_w d=$beam_d gap=$gap\nplat gap=$gap w=$land_w d=$land_d",
        "slide": "gap", "sweep": False, "value": 0,
        "title": "Tightrope",
        "what": "A 1-stud wide, 16-stud long beam between two platforms: walk sideways along its centre line holding D; no jump is needed.",
    },
    "truss_climb": {
        "blocks": "start w=$start_w d=$start_d\ntruss gap=$gap climb=$climb below=$below\ntop w=$land_w d=$land_d",
        "slide": "gap", "sweep": False, "value": 1, "solver": "truss_climb.py", "key": "W", "shift_lock": False,
        "title": "Truss climb",
        "what": "Climbing a truss {climb:g} studs to the platform on top: hold W (no shift lock), walk into the truss, "
                "climb it at 11.2 studs/s (70% of WalkSpeed) and walk off its top onto the platform.",
        "about": "A blocky R15-sized character walks into the truss, climbs at 70% of WalkSpeed and steps onto the "
                 "platform on top. The movement is the dataset simulator's physics (WalkSpeed 16, gravity 196.2), "
                 "rendered in Blender, not a game recording. The purple bar shows time since the run started, the "
                 "character state and the held keys; the key overlay lights them.",
    },
    "truss": {
        "blocks": "start w=$start_w d=$start_d\ntruss gap=$gap climb=$climb below=$below\ntop w=$land_w d=$land_d",
        "slide": "gap", "solver": "truss_climb.py", "key": "W", "shift_lock": False,
        "title": "Truss jump: {gap:g}-stud gap",
        "what": "A truss {gap:g} studs in front of the platform, climbing {climb:g} studs to the platform on top: hold W "
                "(no shift lock), jump at the very end of the platform, fly into the truss and grab it, climb it at "
                "11.2 studs/s (70% of WalkSpeed) and walk off its top onto the platform.",
        "about": "A blocky R15-sized character runs at the truss, jumps at the end of the platform, grabs the truss "
                 "when its body reaches it (or walks straight into it when it is close), climbs at 70% of WalkSpeed "
                 "and steps onto the platform on top. The movement is the dataset simulator's physics (WalkSpeed 16, "
                 "gravity 196.2, default jump height), rendered in Blender, not a game recording. The purple bar shows "
                 "time since the run started, the character state and the held keys; the key overlay lights them.",
    },
    "stickout": {
        "blocks": "start w=$start_w d=$start_d\nwall thick=$thick long=$long stick=$stick high=$high\nlanding gap=$gap drop=$drop w=$land_w d=$land_d",
        "slide": "stick",
        "title": "Stickout: {stick:g} stud{s}",
        "what": "A {thick:g}-stud wall that sticks out {stick:g} studs past the platform's edge, so the body has to "
                "fly forward past the wall's end before it can curve round it: " + HOW + ".",
    },
}

# every plat-route template runs with hop_run.py, W held, no shift lock
for _k in ("staircase_jumps", "squeeze", "long_jump", "jump_up", "jump_down", "precision_jump", "hurdle_jump", "headhitter",
           "chain_jumps", "zigzag_jumps", "tightrope"):
    TEMPLATES[_k] = {**HOP, **TEMPLATES[_k]}


def _num(v):
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except ValueError:
        return v


def _color(v):
    return list(COLORS[v]) if v in COLORS else [int(c) for c in v.split(",")]


def _vec(v):
    return [float(c) for c in v.split(",")]


def parse(text, sliders=None):
    """Block lines -> (parts, settings). $name values come from sliders (then SLIDERS defaults)."""
    vals = {**SLIDERS, **(sliders or {})}
    parts, settings = [], {}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        name, *opts = line.split()
        o = {}
        for kv in opts:
            k, v = kv.split("=", 1)
            v = re.sub(r"\$(\w+)", lambda m: str(vals[m.group(1)]), v)
            o[k] = _num(v)
        mat = o.get("mat", "plastic")
        if name == "start":
            w, d = o.get("w", 6), o.get("d", 6)
            parts.append(WV.box((w, 2, d), (-w / 2, 0, -d / 2), "safe", _color(str(o.get("color", "grey"))), mat, name="start"))
        elif name == "wall":
            t, L, s, h = o.get("thick", 1), o.get("long", 16), o.get("stick", 0), o.get("high", 14)
            parts.append(WV.box((t, h, L + s), (t / 2, h / 2 - 1, (-L + s) / 2), "wall", _color(str(o.get("color", "dark"))),
                                mat, name="wall"))
        elif name == "landing":
            t = next((p["size"][0] for p in parts if p["kind"] == "wall"), 1)
            w, d, gap, drop = o.get("w", 6), o.get("d", 6), o.get("gap", 0), o.get("drop", 0)
            parts.append(WV.box((w, 2, d), (t + gap + w / 2, -drop, -d / 2), "goal", _color(str(o.get("color", "landing"))),
                                mat, name="landing"))
            settings["landing_y"] = -drop
        elif name == "truss":
            g, c, b, x = o.get("gap", 0), o.get("climb", 10), o.get("below", 8), o.get("x", -3)
            parts.append(WV.box((2, c + b, 2), (x, 1 + (c - b) / 2, g + 1), "truss", _color(str(o.get("color", "dark"))),
                                mat, shape="truss", name="truss"))
        elif name == "top":
            tr = next(p for p in parts if p["kind"] == "truss")
            (tx, ty, tz), (_, th, _) = tr["position"], tr["size"]
            w, d = o.get("w", 6), o.get("d", 6)
            parts.append(WV.box((w, 2, d), (tx, ty + th / 2 - 1, tz + 1 + d / 2), "goal", _color(str(o.get("color", "landing"))),
                                mat, name="top"))
        elif name == "plat":
            plats = [p for p in parts if p.get("route") is not None]
            for i in range(int(o.get("rep", 1))):
                w, dd = o.get("w", 6), o.get("d", 6)
                zig = o.get("zig", 0) * (1 if (len(plats) % 2) else -1) if o.get("zig", 0) else 0
                if plats:
                    prev = plats[-1]
                    z0 = prev["position"][2] + prev["size"][2] / 2 + o.get("gap", 0)
                    top = prev["position"][1] + prev["size"][1] / 2 + o.get("rise", 0)
                else:
                    z0, top = -dd, 1.0
                col = o.get("color", "grey" if not plats else "landing")
                p = WV.box((w, 2, dd), (o.get("x", 0) + zig, top - 1, z0 + dd / 2), "safe", _color(str(col)), mat,
                           name="start" if not plats else f"plat{len(plats)}")
                p["route"] = len(plats)
                parts.append(p)
                plats.append(p)
        elif name == "hurdle":
            last = [p for p in parts if p.get("route") is not None][-1]
            (px, py, pz), (sx, sy, sz) = last["position"], last["size"]
            h, t, at = o.get("h", 1), o.get("t", 1), o.get("at", 0)
            far = pz + sz / 2 + at
            parts.append(WV.box((sx, h, t), (px, py + sy / 2 + h / 2, far - t / 2), "wall", _color(str(o.get("color", "red"))),
                                mat, name="hurdle"))
        elif name == "squeeze":
            # two walls on the last plat leaving a w-stud slot in the middle (its centre on the plat's centre line)
            last = [p for p in parts if p.get("route") is not None][-1]
            (px, py, pz), (sx, sy, sz) = last["position"], last["size"]
            w, h = o.get("w", 2), o.get("high", 6)
            side = max(0.5, (sx - w) / 2)
            for sgn in (-1, 1):
                wall = WV.box((side, h, sz), (px + sgn * (w / 2 + side / 2), py + sy / 2 + h / 2, pz), "wall",
                              _color(str(o.get("color", "dark"))), mat, name="squeeze")
                wall["glass"] = float(o.get("glass", 0.35))    # drawn see-through so the body in the slot shows
                parts.append(wall)
        elif name == "ceiling":
            last = [p for p in parts if p.get("route") is not None][-1]
            (px, py, pz), (sx, sy, sz) = last["position"], last["size"]
            t, back, fwd = o.get("t", 1), o.get("back", 3), o.get("fwd", 4)
            bottom = py + sy / 2 + 5 + o.get("room", 1.5)
            far = pz + sz / 2
            parts.append(WV.box((sx + 2, t, back + fwd), (px, bottom + t / 2, far + (fwd - back) / 2), "ceiling",
                                _color(str(o.get("color", "dark"))), mat, name="ceiling"))
        elif name == "part":
            parts.append(WV.box(_vec(str(o["size"])), _vec(str(o["at"])), o.get("kind", "safe"),
                                _color(str(o.get("color", "grey"))), mat, name=o.get("name")))
        elif name == "set":
            settings.update(o)
        else:
            raise ValueError(f"unknown block {name!r} in line: {raw}")
    route = [p for p in parts if p.get("route") is not None]
    if route:                                  # the last platform of a jump route is the goal
        route[-1]["kind"] = "goal"
        settings["landing_y"] = route[-1]["position"][1] + 1 - 1
    return parts, settings


def stage(template, sliders=None, n=None):
    """A stage dict in wrap_variants' format (mirrored: wall on the left, hold D) for one set of slider values."""
    t = TEMPLATES[template]
    base = defaults(template)
    vals = {**base, **(sliders or {})}
    parts, settings = parse(t["blocks"], vals)
    fmt = {**vals, "s": "" if vals.get(t["slide"]) == 1 else "s"}
    wall = next((p for p in parts if p["kind"] in ("wall", "truss")), parts[0])
    physics = {k: settings[k] for k in ("walk", "gravity") if k in settings}
    d = WV.v(n if n is not None else int(vals[t["slide"]]), t["title"].format(**fmt), t["what"].format(**fmt), parts,
             w=wall["size"][0], stick=vals["stick"], physics=physics, night=bool(settings.get("night", 0)),
             landing_y=settings.get("landing_y", 0))
    d["title"] = t["title"].format(**fmt)
    words = {k: w for k, (w, _) in SLIDER_HELP.items()}
    extra = [words[k].format(v) for k, v in (sliders or {}).items() if k != t["slide"] and v != base[k]]
    if extra:                                  # non-default sizes go in the title, e.g. "(2-stud wall, 24 long)"
        d["title"] += f" ({', '.join(extra)})"
    d["template"], d["sliders"] = template, vals
    d["key"], d["shift_lock"] = t.get("key", "D"), t.get("shift_lock", True)
    if "about" in t:
        d["about"] = t["about"]
    if d["key"] == "W" or t.get("route"):      # straight runs and jump routes are not mirrored
        d["mirror"] = False
        return d
    for p in d["parts"]:
        p["position"][0] = -p["position"][0]
    return d


def defaults(template):
    """Every slider's value for a template when not given: the global defaults, then the template's own."""
    return {**SLIDERS, **TEMPLATES[template].get("defaults", {})}


def uses(template):
    """The sliders a template's blocks use, in SLIDERS order."""
    used = set(re.findall(r"\$(\w+)", TEMPLATES[template]["blocks"]))
    return [k for k in SLIDERS if k in used]


def parse_sliders(args):
    """["thick=3", "long=24"] -> {"thick": 3, "long": 24}"""
    out = {}
    for a in args:
        k, v = a.split("=", 1)
        if k not in SLIDERS:
            raise SystemExit(f"unknown slider {k!r}; sliders: {', '.join(SLIDERS)}")
        out[k] = _num(v)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        for k, t in TEMPLATES.items():
            print(f"{k}: slides {t['slide']}\n  " + t["blocks"].replace("\n", "\n  "))
        print("sliders (defaults):", ", ".join(f"{k}={v}" for k, v in SLIDERS.items()))
    else:
        print(json.dumps(stage(sys.argv[1], parse_sliders(sys.argv[2:])), indent=1))
