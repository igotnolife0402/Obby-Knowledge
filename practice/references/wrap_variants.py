"""The 20 wraparound variations used for the animated references (plain Python, no Blender needed).

Each variant is a list of parts with both their simulator role (kind: safe, wall, goal, kill, or decor for
looks only) and their look (colour, material, shape), plus optional physics changes, mirroring and a night
setting. trajectory.py solves each one in the simulator; animate_wrap.py renders the same parts in Blender.

Layout (Roblox studs, before mirroring): the start platform is x -6..0, z -6..0 and the player runs toward +z
along a wall that occupies x 0..w and ends at the platform's front edge (z = 0) or past it (stickout). The landing
is behind the wall at x > w. Mirrored variants flip x.

Technique shown (shift lock): the player faces the wall and holds only one strafe key. Shift lock makes the body
face the camera direction and D always moves to the body's right, so holding D slides the character along the wall;
past its end the player turns the camera toward the wall, which swings the movement round the end onto the landing.
Most variants are mirrored so the wall is on the left of the run and the key is D; variant 7 is the other side (A).
"""

GREY, DARK, STONE = (163, 162, 165), (99, 95, 98), (138, 132, 124)
BLUE, PURPLE, LILAC, RED = (13, 105, 172), (107, 50, 124), (175, 148, 210), (196, 40, 28)
GREEN, YELLOW, ORANGE = (75, 151, 75), (245, 205, 48), (218, 133, 65)
LANDING = (120, 190, 120)

WRAP_SEARCH = {"dx": [-0.85, 0.85], "off": [0.0, 2.5], "a0": [-0.3, 0.8], "a1": [-0.2, 1.6], "t1": [0.0, 0.45],
               "a2": [0.6, 2.6], "t2": [0.0, 0.5], "a3": [1.5, 3.4]}


def box(size, pos, kind="safe", color=GREY, mat="plastic", shape="box", name=None):
    d = {"size": list(size), "position": list(pos), "kind": kind, "color": list(color), "mat": mat, "shape": shape}
    if name:
        d["name"] = name
    return d


def layout(w=1.0, stick=0.0, wall_c=DARK, wall_mat="plastic", plat=(GREY, LANDING), plat_mat="plastic",
           landing_y=0.0, landing_size=(6, 6), landing_gap=0.0, start_w=6.0, wall_h=14.0, wall_len=16.0):
    lx, lz = landing_size
    return [
        box((start_w, 2, 6), (-start_w / 2, 0, -3), "safe", plat[0], plat_mat, name="start"),
        box((w, wall_h, wall_len + stick), (w / 2, wall_h / 2 - 1, (-wall_len + stick) / 2), "wall", wall_c, wall_mat, name="wall"),
        box((lx, 2, lz), (w + landing_gap + lx / 2, landing_y, -lz / 2), "goal", plat[1], plat_mat, name="landing"),
    ]


def v(n, title, what, parts, w=1.0, stick=0.0, **extra):
    d = {"n": n, "title": f"Wraparound {n:02d}: {title}", "what": what, "parts": parts, "w": w, "stick": stick,
         "spawn": [-1.15, 1, -5], "search": dict(WRAP_SEARCH), "mirror": True, "night": False, "physics": {}}
    d.update(extra)
    d["key"] = "D" if d["mirror"] else "A"
    return d


def variants():
    out = [
        v(1, "classic 1-stud wall", "The standard wraparound: a 1-stud wall flush with the platform's edge, landing hidden behind it.",
          layout()),
        v(2, "2-stud wall", "A slightly thicker wall: swing a little further out before curving in.",
          layout(w=2, wall_c=STONE), w=2),
        v(3, "4-stud wall", "A 4-stud wall needs a wider, longer curve around its end.",
          layout(w=4, wall_c=BLUE), w=4),
        v(4, "6-stud wall (hard)", "A very thick wall near the limit of a default jump; the curve is as wide as it can be.",
          layout(w=6, wall_c=PURPLE, plat=(LILAC, LANDING)), w=6),
        v(5, "stickout 1 stud", "The wall sticks out 1 stud past the platform's edge, so go forward first, then turn.",
          layout(stick=1, wall_c=RED), stick=1),
        v(6, "stickout 2.5 studs", "A big stickout: jump early and carry forward well past the wall's end before turning.",
          layout(stick=2.5, wall_c=RED), stick=2.5),
        v(7, "other side (hold A)", "The mirror image: the wall is on your right, so face it and hold A, turning the camera right to swing round its end.",
          layout(wall_c=GREEN), mirror=False),
        v(8, "around a pillar", "A round pillar instead of a wall; arc around its side.",
          [box((6, 2, 6), (-3, 0, -3), name="start"),
           box((3, 16, 3), (1.5, 7, -1.5), "wall", STONE, shape="cylinder", name="pillar"),
           box((6, 2, 6), (6, 0, -3), "goal", LANDING, name="landing")], w=3),
        v(9, "brick wall, wooden platforms", "Classic-obby materials; materials change the look, not the jump.",
          layout(w=2, wall_c=STONE, wall_mat="brick", plat=(ORANGE, ORANGE), plat_mat="wood"), w=2),
        v(10, "ledge round the corner", "A 1-stud ledge runs round the wall's end, so a small hop is enough.",
          [box((6, 2, 6), (-3, 0, -3), name="start"),
           box((1, 14, 16), (0.5, 6, -8), "wall", DARK, name="wall"),
           box((3, 2, 1), (0.5, 0, 0.5), "safe", YELLOW, name="ledge"),
           box((1, 2, 4), (1.5, 0, -1.5), "safe", YELLOW, name="ledge2"),
           box((6, 2, 6), (5, 0, -3), "goal", LANDING, name="landing")]),
        v(11, "from a thin ledge", "The start is only 2 studs wide, so you cannot line up from far away.",
          layout(start_w=2, wall_c=DARK), search={**WRAP_SEARCH, "dx": [-0.6, 0.6]}),
        v(12, "onto a 2x2", "The landing behind the wall is a 2 x 2 block: a wrap and a precision jump at once.",
          layout(landing_size=(2, 2), wall_c=BLUE)),
        v(13, "wrap up", "The landing is 3 studs higher, so the top of the jump must come at the end of the wrap.",
          layout(landing_y=3, wall_c=GREEN)),
        v(14, "wrap down", "The landing is 5 studs lower: more air time, but do not overshoot.",
          layout(landing_y=-5, wall_c=ORANGE)),
        v(15, "tower wall", "A tall tower wall: you cannot see the landing at all until you are round the end.",
          layout(wall_c=PURPLE, plat=(LILAC, LANDING), wall_h=30) +
          [box((1, 40, 60), (-14, 12, -10), "decor", PURPLE, name="tower side")]),
        v(16, "neon night", "The classic wrap in a dark neon style; glowing platforms are still plain solid parts.",
          layout(wall_c=(70, 66, 110), plat=((0, 255, 255), (255, 0, 191)), plat_mat="neon"), night=True),
        v(17, "kill-brick edge", "A red kill strip on the wall's end: pass it without touching it.",
          layout(w=2) + [box((0.5, 14, 0.5), (2.25, 6, 0.25), "kill", RED, "neon", name="kill strip")], w=2),
        v(18, "speed game (WalkSpeed 24)", "A game with WalkSpeed 24: the same wrap happens faster and carries further.",
          layout(w=3, wall_c=BLUE), w=3, physics={"walk": 24}),
        v(19, "low gravity", "Gravity halved (jump height kept): you float longer, so the curve is slower and wider.",
          layout(w=4, wall_c=PURPLE), w=4, physics={"gravity": 98.1}),
        v(20, "gap behind the wall", "The landing starts 2 studs past the wall, so the wrap must also cover a gap.",
          layout(landing_gap=2, wall_c=DARK)),
    ]
    for d in out:
        if d["mirror"]:
            for p in d["parts"]:
                p["position"][0] = -p["position"][0]
    return out


def sim_stage(d):
    """The simulator stage for a variant (unmirrored: the simulator's controller turns right)."""
    parts = []
    for p in d["parts"]:
        if p["kind"] == "decor":
            continue
        pos = list(p["position"])
        if d["mirror"]:
            pos[0] = -pos[0]
        parts.append({"size": p["size"], "position": pos, "kind": p["kind"], "name": p.get("name", "")})
    return {"id": f"wrap_variant_{d['n']:02d}", "parts": parts, "spawn": d["spawn"], "search": d["search"], "timeout": 3.5}
