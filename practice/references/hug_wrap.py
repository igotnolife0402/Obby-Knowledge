"""Tightest possible shift-lock wraparound runs, solved in seconds, for any obstacle written as block lines.

    python -I practice/references/hug_wrap.py <out folder> [template] [first] [last] [slider=value ...] [--step=S] [--sweep=slider]

The stage comes from an obby_blocks.py template (wraparound, stickout, ...). The template's slider (wall thickness
for wraparound, stickout length for stickout) is swept from first (default 1) upward in steps of S (default 1) until
the run fails, so a video always goes from 1 to the maximum; give last to stop earlier. Any other slider can be fixed
with slider=value (thick, long, stick, high, gap, drop), e.g. a stickout around a 2-stud wall:

    python -I practice/references/hug_wrap.py out stickout thick=2

Each solved size is written as path_NN.json (NN = slider value; hundredths when the step is under 1).
--stickout is kept as a short form of the stickout template.

How the wrap is done (shift lock on, the body faces the camera, only D is held so the body moves to its right):
- Run along the wall hugging it: the body's front is 0.05 studs from the wall face.
- Near the wall's end the camera starts to turn, so the movement slants round the corner instead of going out wide.
- Space is pressed on the very last moment the platform still holds you (the end of the platform: maximum distance).
- In the air the camera keeps turning: across the wall's end, then round toward the landing. The turn never goes
  past 180 degrees, so the body never turns back into the wall: it lands cleanly moving away from the wall's end.
- Speed is WalkSpeed 16 the whole time and the landing is level with the start: no drop, nothing speeds up.

The body is never allowed to touch the wall: the torso and arms (4 wide, 1 deep) and the head (1.25) keep at least
CLEAR studs from it at every 1/240 s physics step. Among all clearing runs the solver keeps the one that stays closest
to the wall on average: the shortest route round the end, which is what makes thick walls reachable.

Physics are the dataset simulator's (practice/sim.py, measured in Roblox): WalkSpeed 16, gravity 196.2, the measured
jump rise, standing / jumping up to SUPPORT past an edge and landing up to LAND outside a part's top.
The solver is a cross-entropy search over the camera-turn schedule (when it starts, the angle held across the wall's
end, the turn speeds and the final angle), all candidates simulated at once with numpy.
"""
import json
import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import sim  # noqa: E402
import obby_blocks as OB  # noqa: E402
import wrap_variants as WV  # noqa: E402

DT = 1 / 240
CLEAR = 0.05                     # studs: the closest the body may come to the wall (never touching it)
SHAPES = [(2.0, 0.5), (0.625, 0.625)]   # (half along the movement, half toward the wall): torso + arms, head
SPAWN_Z = -5.0
T_MAX = 1.6
BOUNDS = np.array([[-0.1, 0.15],      # t0: when the camera starts turning, s after reaching the wall's end line
                   [20.0, 120.0],     # a1: the angle held across the wall's end (90 = straight across)
                   [100.0, 9000.0],   # r1: first turn speed, deg/s
                   [0.0, 1.0],        # hold: s at a1
                   [100.0, 9000.0],   # r2: second turn speed, deg/s
                   [0.0, 1.0]])       # f: final angle, as a fraction from a1 to 180


def rect(p):
    (sx, _, sz), (px, py, pz) = p["size"], p["position"]
    return px - sx / 2, px + sx / 2, pz - sz / 2, pz + sz / 2, py + p["size"][1] / 2


def angle_at(P, t):
    t0, a1, r1, hold, r2, f = P.T
    a2 = a1 + f * (180.0 - a1)
    s = t - t0
    t1 = a1 / r1
    first = np.clip(s, 0, None) * r1
    ang = np.where(s <= t1, np.minimum(first, a1), a1 + np.clip(s - t1 - hold, 0, None) * r2)
    ang = np.where(s > t1, np.minimum(ang, a2), ang)
    return np.radians(np.clip(ang, 0, 180))


def separation(x, z, a, r):
    """SAT separation (>0 = apart, a lower bound on the distance) between the body and an axis-aligned rect."""
    x0, x1, z0, z1 = r[:4]
    cx, cz, ex, ez = (x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, (z1 - z0) / 2
    ux, uz = np.sin(a), np.cos(a)                 # movement direction
    vx, vz = uz, -ux                              # toward the body's front (the wall side)
    dx, dz = x - cx, z - cz
    best = np.full_like(x, np.inf)
    for hu, hv in SHAPES:
        s1 = np.abs(dx) - ex - (hu * np.abs(ux) + hv * np.abs(vx))
        s2 = np.abs(dz) - ez - (hu * np.abs(uz) + hv * np.abs(vz))
        s3 = np.abs(dx * ux + dz * uz) - hu - (ex * np.abs(ux) + ez * np.abs(uz))
        s4 = np.abs(dx * vx + dz * vz) - hv - (ex * np.abs(vx) + ez * np.abs(vz))
        best = np.minimum(best, np.maximum(np.maximum(s1, s2), np.maximum(s3, s4)))
    return best


def held(r, x, z, margin):
    x0, x1, z0, z1 = r[:4]
    mx = min(margin, sim.SUPPORT * 0.55)
    return (x0 - mx <= x) & (x <= x1 + mx) & (z0 - margin <= z) & (z <= z1 + margin)


def simulate(P, st, record=False, xs=None):
    """All rows of P at once. Returns score, landed, min clearance, mean air clearance (and frames if record)."""
    n = len(P)
    wall, start, goal = st["wall"], st["start"], st["goal"]
    x = np.full(n, st["x_hug"] if xs is None else xs)
    z = np.full(n, SPAWN_Z)
    y = np.full(n, start[4] + sim.BODY_DOWN)
    vy = np.zeros(n)
    grounded = np.ones(n, bool)
    alive = np.ones(n, bool)
    landed = np.zeros(n, bool)
    minc = np.full(n, np.inf)
    air_sum, air_n = np.zeros(n), np.zeros(n)
    miss = np.full(n, 99.0)
    t_edge = (start[3] - SPAWN_Z) / sim.WALK
    frames, jumped_at = [], None
    steps = int(T_MAX / DT)
    for k in range(steps):
        t = k * DT
        a = angle_at(P, np.full(n, t - t_edge))
        mx, mz = np.sin(a), np.cos(a)
        nx, nz = x + mx * sim.WALK * DT, z + mz * sim.WALK * DT
        jump = grounded & alive & ~held(start, nx, nz, sim.SUPPORT)     # last moment the platform holds you
        if record and jump[0]:
            jumped_at = t
        vy = np.where(jump, sim.V_JUMP, vy)
        grounded &= ~jump
        x = np.where(alive, nx, x)
        z = np.where(alive, nz, z)
        air = alive & ~grounded
        ny = y + vy * DT
        vy = np.where(air, vy - sim.GRAVITY * DT, vy)
        top = goal[4]
        cross = air & (vy < 0) & (ny - sim.BODY_DOWN <= top) & (y - sim.BODY_DOWN >= top - 1e-6)
        on_goal = cross & held(goal, x, z, sim.LAND)
        landed |= on_goal
        gx0, gx1, gz0, gz1 = goal[:4]
        d_goal = np.hypot(np.maximum(np.maximum(gx0 - sim.LAND - x, x - gx1 - sim.LAND), 0),
                          np.maximum(np.maximum(gz0 - sim.LAND - z, z - gz1 - sim.LAND), 0))
        miss = np.where(cross & ~on_goal, np.minimum(miss, d_goal), miss)
        y = np.where(air & ~on_goal, ny, np.where(on_goal, top + sim.BODY_DOWN, y))
        sep = separation(x, z, a, wall)
        minc = np.where(alive, np.minimum(minc, sep), minc)
        air_sum += np.where(air, sep, 0)
        air_n += air
        if record:
            if k % 4 == 0 or on_goal[0]:
                state = "Running" if grounded[0] else ("Jumping" if vy[0] > 0 else "Freefall")
                frames.append([round(t, 3), round(float(x[0]), 3), round(float(y[0]), 3), round(float(z[0]), 3),
                               round(float(mx[0]), 3), round(float(mz[0]), 3), int(jumped_at is not None and abs(t - jumped_at) < 4 * DT), state])
        alive &= ~on_goal & ~(y - sim.BODY_DOWN < top - 6)
        if not alive.any():
            break
    mean_air = air_sum / np.maximum(air_n, 1)
    ok = landed & (minc >= CLEAR - 1e-6)
    short = np.where(landed, 0.0, np.minimum(miss, 20) + 1.0)
    score = np.where(ok, 100.0 - mean_air, -short - 20 * np.clip(CLEAR - 1e-6 - minc, 0, None))
    return score, landed, minc, mean_air, frames


def stage_geometry(d):
    st = WV.sim_stage(d)
    parts = {p["kind"]: p for p in st["parts"] if p["kind"] in ("wall", "goal")}
    start = next(p for p in st["parts"] if p.get("name") == "start" or p["kind"] == "safe")
    wall = rect(parts["wall"])
    return {"wall": wall, "goal": rect(parts["goal"]), "start": rect(start),
            "x_hug": wall[0] - SHAPES[1][1] - CLEAR}


def bounds(st):
    """The turn may start later on a stickout: the body first has to fly past the wall's end."""
    b = BOUNDS.copy()
    b[0, 1] += max(0.0, st["wall"][3] - st["start"][3]) / sim.WALK
    return b


def solve(d, rng, iters=30, n=400):
    st = stage_geometry(d)
    st["bounds"] = bounds(st)
    lo, hi = st["bounds"][:, 0], st["bounds"][:, 1]
    mu, sd = (lo + hi) / 2, (hi - lo) / 2
    best, best_s = None, -np.inf
    for _ in range(iters):
        P = np.clip(mu + sd * rng.standard_normal((n, len(lo))), lo, hi)
        s, *_ = simulate(P, st)
        i = np.argsort(s)[::-1][: n // 10]
        if s[i[0]] > best_s:
            best_s, best = s[i[0]], P[i[0]].copy()
        mu = 0.7 * P[i].mean(0) + 0.3 * mu
        sd = np.maximum(0.7 * P[i].std(0) + 0.3 * sd, (hi - lo) * 0.005)
    return best, best_s, st


def robustness(p, st, rng, n=400):
    J = p + rng.standard_normal((n, len(p))) * np.array([0.02, 3.0, p[2] * 0.06, 0.02, p[4] * 0.06, 0.02])
    J = np.clip(J, st["bounds"][:, 0], st["bounds"][:, 1])
    s, landed, minc, *_ = simulate(J, st)
    return float(landed.mean()), float((s > 0).mean())


def save(d, p, st, out, rng):
    s, landed, minc, mean_air, frames = simulate(p[None, :], st, record=True)
    land_rate, clean_rate = robustness(p, st, rng)
    if d["mirror"]:
        frames = [[f[0], -f[1], f[2], f[3], -f[4], f[5], f[6], f[7]] for f in frames]
    names = ["turn_start_after_edge_s", "angle_across_end_deg", "turn_speed_1_deg_s", "hold_s", "turn_speed_2_deg_s",
             "final_angle_fraction"]
    d.update({"controller": {k: round(float(v), 3) for k, v in zip(names, p)},
              "success_rate_with_small_errors": land_rate, "clean_rate_with_small_errors": clean_rate,
              "frame_keys": ["t", "x", "y", "z", "move_x", "move_z", "jump", "state"], "frames": frames,
              "root_to_feet": sim.BODY_DOWN, "exact_facing": True, "closest_to_wall": round(float(minc[0]), 3),
              "mean_air_distance_to_wall": round(float(mean_air[0]), 3),
              "physics_used": {"walk_speed": sim.WALK, "gravity": sim.GRAVITY, "jump_height_rise": sim.RISE}})
    out.write_text(json.dumps(d), encoding="utf-8")
    return bool(landed[0]), float(minc[0]), float(mean_air[0]), land_rate


def main(out, template="wraparound", fixed=None, first=1, last=None, step=1, sweep=None):
    """Sweep the template's slider from first upward (step studs) until the run fails, or up to last."""
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1)
    slide = sweep or OB.TEMPLATES[template]["slide"]   # --sweep=<slider> sweeps any slider
    if not sweep and not OB.TEMPLATES[template].get("sweep", True):     # a simple move: one clip, no sweep
        first = last = OB.TEMPLATES[template]["value"]
    v, best = first, None
    while last is None or v <= last + 1e-9:
        d = OB.stage(template, {**(fixed or {}), slide: v}, n=int(round(v * 100)) if step < 1 else int(v))
        if d["physics"]:
            raise SystemExit("hug_wrap.py uses the default physics only; drop the 'set walk/gravity' line")
        p, s, st = solve(d, rng)
        if s < 0:
            print(f"{slide}={v:g}: no clean run (best miss {-s:.2f}); the maximum is "
                  f"{'none' if best is None else f'{best:g}'}")
            break
        ok, minc, mean_air, rate = save(d, p, st, out / f"path_{d['n']:02d}.json", rng)
        print(f"{slide}={v:g}: closest {minc:.3f}, mean air distance {mean_air:.2f}, lands {rate:.0%} with small errors")
        best, v = v, round(v + step, 6)
        if v > 40:
            break


if __name__ == "__main__":
    args = sys.argv[1:]
    out, rest = args[0], args[1:]
    template = "stickout" if "--stickout" in rest else "wraparound"
    nums, fixed, step = [], {}, 1.0
    sweep = None
    for a in rest:
        if a in OB.TEMPLATES:
            template = a
        elif a.startswith("--step="):
            step = float(a.split("=", 1)[1])
        elif a.startswith("--sweep="):
            sweep = a.split("=", 1)[1]
        elif "=" in a:
            fixed.update(OB.parse_sliders([a]))
        elif not a.startswith("--"):
            nums.append(float(a))
    main(out, template, fixed, nums[0] if nums else 1, nums[1] if len(nums) > 1 else None, step, sweep)
