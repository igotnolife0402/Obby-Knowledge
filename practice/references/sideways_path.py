"""Solve the classic wraparound the shift-lock way: face the wall, hold only D, and turn the camera smoothly.

    python -I practice/references/sideways_path.py <out path_NN.json> [variant number, default 1]
    python -I practice/references/sideways_path.py walls <out folder> [first] [last]   (tightest wrap per wall thickness)

Unlike trajectory.py (which uses the simulator's three-step steering), this run is fully sideways:
- Before the jump the movement is exactly along the wall (straight +z), so with D held the body faces the wall at
  exactly 90 degrees, hugging it with a small gap (it does not clip into it).
- After the jump the camera turns at a steady rate toward the wall; D keeps moving the body to its right, so the
  movement direction turns with the camera and the body stays exactly 90 degrees to it the whole time.
The camera turn has a hold in the middle: turn to 90 degrees, keep moving straight across the wall's end for a
moment (needed for thick walls), then turn the rest of the way. The "walls" mode picks, for each wall thickness,
the clearing run that stays closest to the wall on average (never closer than the hug gap): the tightest line is
the shortest one, which is what makes the thickest walls possible.
The body box is turned to match (1 stud deep toward the wall, 2 wide along it). Writes the same format as
trajectory.py, so animate_wrap.py renders it unchanged.
"""
import json
import math
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import sim  # noqa: E402
import wrap_variants as WV  # noqa: E402

GAP = 0.7            # root to the wall face: the head (1.25 deep) is the deepest part, so this leaves ~0.07 studs
ORIG_HEADING = sim.heading


def run(stage, q, record=False):
    """q: off (z where Space is pressed), delay (s after the jump before the camera turns), rate (deg/s), hold (s spent
    going straight at 90 degrees, across the wall's end), final (deg)."""
    p = {"dx": 0.0, "off": q["off"], "a0": 0.0, "a1": 0.0, "t1": 0.0, "a2": 0.0, "t2": 0.0, "a3": 0.0}
    plain = sim.simulate(stage, p, record=True)                  # straight run: find when Space is pressed
    tj = next((f[0] for f in plain["frames"] if f[6]), None)
    if tj is None:
        return plain
    ticks = {"n": -1}

    def heading(_a):
        ticks["n"] += 1
        t = ticks["n"] * sim.CONTROL_DT
        s = t - tj - q["delay"]
        t90 = 90.0 / q["rate"]
        hold = q.get("hold", 0.0)
        if s <= 0:
            turn = 0.0
        elif s <= t90:
            turn = q["rate"] * s
        elif s <= t90 + hold:
            turn = 90.0
        else:
            turn = min(q["final"], 90.0 + q["rate"] * (s - t90 - hold))
        # the body is 2 wide along the movement and 1 deep toward the wall; turn its collision box with it
        a = math.radians(turn)
        sim.BODY_HALF_W = abs(math.sin(a)) * 1.0 + abs(math.cos(a)) * 0.5
        sim.BODY_HALF_D = abs(math.cos(a)) * 1.0 + abs(math.sin(a)) * 0.5
        return ORIG_HEADING(a)

    sim.heading = heading
    try:
        return sim.simulate(stage, p, record=record)
    finally:
        sim.heading = ORIG_HEADING
        sim.BODY_HALF_W, sim.BODY_HALF_D = 0.5, 1.0


def clearance(stage, frames):
    """Smallest horizontal distance from the root to any wall part (while level with it), over the whole run."""
    walls = [b for b in sim.boxes(stage) if b["kind"] in ("wall", "kill")]
    best = 99.0
    for f in frames:
        x, y, z = f[1], f[2], f[3]
        for b in walls:
            if y - sim.BODY_DOWN < b["y1"] and y + sim.BODY_UP > b["y0"]:
                dx = max(b["x0"] - x, 0.0, x - b["x1"])
                dz = max(b["z0"] - z, 0.0, z - b["z1"])
                best = min(best, math.hypot(dx, dz))
    return best


def hug(stage, frames):
    """Mean horizontal distance to the wall over the airborne frames (lower = tighter line)."""
    walls = [b for b in sim.boxes(stage) if b["kind"] == "wall"]
    ds = []
    for f in frames:
        if f[7] == "Running":
            continue
        x, z = f[1], f[3]
        ds.append(min(math.hypot(max(b["x0"] - x, 0.0, x - b["x1"]), max(b["z0"] - z, 0.0, z - b["z1"])) for b in walls))
    return sum(ds) / max(len(ds), 1)


def edge_off(stage):
    """The latest point Space can be pressed and still jump from the ground: the very end of the platform."""
    off = 2.0
    while off > -3:
        q = {"off": off, "delay": 9.0, "rate": 1.0, "hold": 0.0, "final": 0.0}
        if any(f[7] == "Jumping" for f in run(stage, q, record=True)["frames"]):   # a real jump, not walking off
            return off
        off -= 0.02
    return 0.0


def solve(d, samples=4000):
    """Returns (best controller, robustness, run, stage) or None.
    Space is pressed at the very end of the platform (maximum distance), and the camera turn stops at exactly 180
    degrees, so after the wrap the body moves straight away along the wall's back and lands cleanly (it never turns
    back into the wall). Only the turn's start, speed and the straight part across the wall's end are searched."""
    stage = WV.sim_stage(d)
    wall = next(p for p in stage["parts"] if p["kind"] == "wall")
    stage["spawn"] = [wall["position"][0] - wall["size"][0] / 2 - GAP, 1, -5]
    sim.BODY_HALF_W, sim.BODY_HALF_D = 0.5, 1.0
    rng = random.Random(1)
    e = edge_off(stage)
    bounds = {"off": (e, e), "delay": (0.0, 0.25), "rate": (200.0, 8000.0), "hold": (0.0, 0.5), "final": (180.0, 180.0)}
    ok = lambda q: (lambda o: o["result"] == "cleared" and clearance(stage, o["frames"]) >= GAP - 0.02 and o)(run(stage, q, record=True))  # noqa: E731
    clears = []
    for _ in range(samples):
        q = {k: rng.uniform(*b) for k, b in bounds.items()}
        o = ok(q)
        if o:
            clears.append((hug(stage, o["frames"]), q))
    if not clears:
        return None
    clears.sort(key=lambda c: c[0])
    best_h, best = clears[0]
    for _ in range(600):                                       # tighten: small random steps that keep clearing
        q = {k: min(max(v + rng.gauss(0, (bounds[k][1] - bounds[k][0]) * 0.03), bounds[k][0]), bounds[k][1]) for k, v in best.items()}
        o = ok(q)
        if o and hug(stage, o["frames"]) < best_h:
            best_h, best = hug(stage, o["frames"]), q
    hits = 0
    for _ in range(40):
        j = {"off": best["off"] - abs(rng.gauss(0, 0.25)), "delay": max(0.0, best["delay"] + rng.gauss(0, 0.03)),
             "rate": best["rate"] * rng.gauss(1, 0.08), "hold": max(0.0, best["hold"] + rng.gauss(0, 0.03)),
             "final": 180.0}
        hits += run(stage, j)["result"] == "cleared"
    return best, hits / 40, run(stage, best, record=True), stage


def save(d, out, best, rate, res, stage):
    frames = res["frames"]
    if d["mirror"]:
        frames = [[f[0], -f[1], f[2], f[3], -f[4], f[5], f[6], f[7]] for f in frames]
    d.update({"controller": {k: round(v, 3) for k, v in best.items()}, "success_rate_with_small_errors": rate,
              "frame_keys": ["t", "x", "y", "z", "move_x", "move_z", "jump", "state"], "frames": frames,
              "root_to_feet": sim.BODY_DOWN, "exact_facing": True, "mean_air_distance_to_wall": round(hug(stage, res["frames"]), 2),
              "physics_used": {"walk_speed": sim.WALK, "gravity": sim.GRAVITY, "jump_height_rise": sim.RISE}})
    pathlib.Path(out).write_text(json.dumps(d), encoding="utf-8")


def walls(out, first=1, last=9):
    """For each wall thickness, the tightest wrap onto the highest landing that can still be reached: at default
    physics a level jump only carries about 8.7 studs, so thick walls need the landing lower (more air time)."""
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for w in range(first, last + 1):
        d = make_wall(w, 0)
        r_ = solve(d, samples=6000)
        if r_ is None:
            print(f"{w}: impossible on a level landing")
            continue
        save(d, out / f"path_{w:02d}.json", *r_)
        print(f"{w}: hug {d['mean_air_distance_to_wall']}, robust {d['success_rate_with_small_errors']:.0%}, {d['controller']}")


def make_wall(w, landing_y):
    what = (f"A {w}-stud thick wall, wrapped as tight as possible: shift lock on, face the wall, hold D, and turn the "
            "camera so the body stays as close to the wall as it can the whole way round (never touching it).")
    if landing_y < 0:
        what += (f" The landing is {-landing_y} studs lower than the start: the lowest drop that makes a {w}-stud wrap "
                 "possible at default WalkSpeed 16 and gravity 196.2, because a level jump only carries about 8.7 studs.")
    else:
        what += " The landing is level with the start."
    d = WV.v(w, f"{w}-stud wall", what, WV.layout(w=w, landing_y=landing_y), w=w)
    d["title"] = f"Wraparound: {w}-stud wall" + (f", landing {-landing_y} lower" if landing_y < 0 else "")
    d["landing_y"] = landing_y
    for p in d["parts"]:
        p["position"][0] = -p["position"][0]                       # WV.v does not mirror; variants() does it
        if p["kind"] == "wall":                                    # reach below the landing, so there is no way under
            top = p["position"][1] + p["size"][1] / 2
            bottom = min(p["position"][1] - p["size"][1] / 2, landing_y - 8)
            p["size"][1] = top - bottom
            p["position"][1] = (top + bottom) / 2
    return d


def main(out, n=1):
    d = next(v for v in WV.variants() if v["n"] == n)
    stage = WV.sim_stage(d)
    wall = next(p for p in stage["parts"] if p["kind"] == "wall")
    face_x = wall["position"][0] - wall["size"][0] / 2               # the wall's face toward the start platform
    stage["spawn"] = [face_x - GAP, 1, -5]
    sim.BODY_HALF_W, sim.BODY_HALF_D = 0.5, 1.0                       # body turned sideways: thin toward the wall
    rng = random.Random(1)
    bounds = {"off": (-2.5, 0.8), "delay": (0.0, 0.3), "rate": (150.0, 700.0), "final": (110.0, 240.0)}
    clears = []
    for _ in range(3000):
        q = {k: rng.uniform(*b) for k, b in bounds.items()}
        o = run(stage, q, record=True)
        if o["result"] == "cleared" and clearance(stage, o["frames"]) >= GAP - 0.02:   # never closer than the hug
            clears.append(q)
    if not clears:
        sys.exit("no sideways solution")

    def robust(q, k=12):
        ok = 0
        for _ in range(k):
            j = {"off": q["off"] + rng.gauss(0, 0.25), "delay": max(0.0, q["delay"] + rng.gauss(0, 0.03)),
                 "rate": q["rate"] * rng.gauss(1, 0.08), "final": q["final"] + rng.gauss(0, 8)}
            ok += run(stage, j)["result"] == "cleared"
        return ok / k

    best = max(clears[:60], key=robust)
    rate = robust(best, 40)
    res = run(stage, best, record=True)
    frames = res["frames"]
    if d["mirror"]:
        frames = [[f[0], -f[1], f[2], f[3], -f[4], f[5], f[6], f[7]] for f in frames]
    d.update({"title": d["title"] + " (fully sideways)", "controller": {k: round(v, 3) for k, v in best.items()},
              "success_rate_with_small_errors": rate, "frame_keys": ["t", "x", "y", "z", "move_x", "move_z", "jump", "state"],
              "frames": frames, "root_to_feet": sim.BODY_DOWN, "exact_facing": True,
              "physics_used": {"walk_speed": sim.WALK, "gravity": sim.GRAVITY, "jump_height_rise": sim.RISE}})
    pathlib.Path(out).write_text(json.dumps(d), encoding="utf-8")
    print(f"clearance {clearance(stage, res['frames']):.2f};", f"{len(clears)} clears; best {d['controller']}, robust {rate:.0%}, {len(frames)} frames, start x {frames[0][1]}")


if __name__ == "__main__":
    if sys.argv[1] == "walls":
        walls(sys.argv[2], *(int(a) for a in sys.argv[3:]))
    else:
        main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
