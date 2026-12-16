"""A small, fast obby physics simulator and reward function, calibrated on Roblox Studio bot runs.

It is NOT Roblox's engine. It is a box-and-point model tuned so that its limits match what the
Studio bot measured (docs/measured_in_studio.md): run speed, jump rise and air time, how far past an
edge you can still jump, how far past a landing edge you can still land, and how high you are
carried up when you jump into a ledge. Use it to score many attempts quickly (training, search,
reward shaping); confirm anything that matters in Studio with studio/bot_bench.lua.

practice/evaluate.py --sim-agreement measures how often the simulator agrees with Studio on the
recorded runs in practice/runs.

Coordinates follow the practice stages: forward is +z, the start platform's front edge is z = 0.
The simulated character is a root point with a body box around it.

Usage as a library:
    from sim import simulate, reward
    out = simulate(stage, params)          # params = controller params (see studio/bot_bench.lua)
    r = reward(stage, out)
"""
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
MEASURED = json.loads((ROOT / "data" / "measured.json").read_text(encoding="utf-8"))


def m(key):
    return MEASURED[key]["value"]


DT = 1 / 240                      # Roblox physics step
CONTROL_DT = 1 / 60               # the bot sends inputs once per frame
WALK = 16.0
GRAVITY = 196.2
RISE = m("jump_rise_measured")                 # root rise of a default jump, studs
V_JUMP = math.sqrt(2 * GRAVITY * RISE)
# The simulator models the R6 rig (the dataset is built on R6): measured R6 numbers, R6 body (data/measured.json r6_body)
RIG = "R6"
SUPPORT = m("latest_jump_past_edge_r6")        # root can be this far past an edge and still stand / jump
BODY_HALF_W = 1.0                              # half width of the body box (R6 torso, 2 wide)
BODY_HALF_D = 0.5                              # half depth (R6 torso, 1 deep)
BODY_DOWN = 3.0                                # root to feet (R6: root at the torso centre, torso half 1 + legs 2)
BODY_UP = 2.0                                  # root to top of head (R6: torso half 1 + head 1)
LEGS = 2.0                                     # feet to the bottom of the torso (R6 and R15 legs are 2 studs)
TORSO_TOUCH = 1.0                              # the bottom half of the 2-stud torso
# Ledge climb (the owner's rule): jumping into a ledge, the body is carried up onto it as long as the bottom of the
# torso touches the ledge: the ledge's top is no higher than the middle of the torso (the bottom half of the torso is
# against the ledge). In feet terms: the feet may be up to LEGS + TORSO_TOUCH = 3 studs below the ledge's top.
# A default jump rises 7.3 (feet peak 7.4 above the floor), so ledges up to about 10.4 studs are climbed: 10 is,
# 11 is not (the older Studio bot measurement, 9.0 for R15, was too low). Facing forward only: sideways in shift
# lock the body cannot climb (practice/references/hop_run.py climb_reach).
CLIMB = LEGS + TORSO_TOUCH
LAND = m("sim_landing_margin")                 # landing: root may be this far outside a part's top and still land (fitted)


def heading(a):
    return math.sin(a), math.cos(a)


def boxes(stage):
    out = []
    for p in stage["parts"]:
        (sx, sy, sz), (px, py, pz) = p["size"], p["position"]
        out.append({"kind": p["kind"], "x0": px - sx / 2, "x1": px + sx / 2, "y0": py - sy / 2, "y1": py + sy / 2,
                    "z0": pz - sz / 2, "z1": pz + sz / 2})
    return out


def _support(b, x, z, margin=None):
    mz = SUPPORT if margin is None else margin
    mx = min(mz, SUPPORT * 0.55)
    return b["x0"] - mx <= x <= b["x1"] + mx and b["z0"] - mz <= z <= b["z1"] + mz


def _overlaps(b, x, y, z, shrink=0.0):
    return (b["x0"] < x + BODY_HALF_W - shrink and x - BODY_HALF_W + shrink < b["x1"] and b["z0"] < z + BODY_HALF_D - shrink
            and z - BODY_HALF_D + shrink < b["z1"] and b["y0"] < y + BODY_UP and y - BODY_DOWN + 0.3 < b["y1"])


def simulate(stage, p, record=False):
    """Run the waypoint-heading controller (studio/bot_bench.lua) through the stage."""
    bx = boxes(stage)
    sx, sy, sz = stage["spawn"]
    x, y, z = sx + p.get("dx", 0.0), sy + BODY_DOWN, sz
    vy = 0.0
    grounded, jumped, tj = True, False, None
    t, frames, result = 0.0, [], None
    timeout = stage.get("timeout", 3.0)
    move = (0.0, 0.0)
    jump_now = False
    next_control = 0.0
    while result is None:
        if t >= next_control - 1e-9:
            next_control += CONTROL_DT
            jump_now = False
            if stage.get("jump") is False or p.get("jump") is False:
                move = heading(p["a0"])
            elif not jumped:
                move = heading(p["a0"])
                if z >= p["off"]:
                    jumped, tj, jump_now = True, t, True
            else:
                d = t - tj
                a = p["a1"] if d < p["t1"] else p["a2"] if d < p["t1"] + p["t2"] else p["a3"]
                move = heading(a)
            if record:
                state = "Running" if grounded else ("Jumping" if vy > 0 else "Freefall")
                frames.append([round(t, 3), round(x, 2), round(y, 2), round(z, 2), round(move[0], 2), round(move[1], 2), int(jump_now), state])
        if jump_now and grounded:
            vy, grounded = V_JUMP, False
        jump_now = False
        nx, nz = x + move[0] * WALK * DT, z + move[1] * WALK * DT
        # walls: block horizontal movement into a part the body overlaps (unless it is low enough to be carried up)
        for b in bx:
            if b["kind"] == "kill":
                continue
            if _overlaps(b, nx, y, nz, 0.05):
                feet = y - BODY_DOWN
                if b["y1"] - feet <= CLIMB and vy > -5:
                    y = b["y1"] + BODY_DOWN
                    vy = 0.0
                    continue
                if not _overlaps(b, nx, y, z, 0.05):
                    nz = z
                elif not _overlaps(b, x, y, nz, 0.05):
                    nx = x
                else:
                    nx, nz = x, z
        x, z = nx, nz
        if not grounded:
            vy -= GRAVITY * DT
            ny = y + vy * DT
            for b in bx:
                if b["kind"] == "kill":
                    continue
                # ceiling
                if vy > 0 and b["x0"] < x + BODY_HALF_W and x - BODY_HALF_W < b["x1"] and b["z0"] < z + BODY_HALF_D and z - BODY_HALF_D < b["z1"] \
                        and y + BODY_UP <= b["y0"] < ny + BODY_UP:
                    ny, vy = b["y0"] - BODY_UP, 0.0
                # floor
                if vy <= 0 and _support(b, x, z, LAND) and ny - BODY_DOWN <= b["y1"] <= y - BODY_DOWN + 1e-6:
                    ny, vy, grounded = b["y1"] + BODY_DOWN, 0.0, True
            y = ny
        else:
            if not any(_support(b, x, z) and abs((y - BODY_DOWN) - b["y1"]) < 0.05 for b in bx if b["kind"] != "kill"):
                grounded = False
        t += DT
        for b in bx:
            if b["kind"] == "kill" and _overlaps(b, x, y, z):
                result = "died_kill"
        if result is None and grounded:
            for b in bx:
                if b["kind"] == "goal" and _support(b, x, z) and abs((y - BODY_DOWN) - b["y1"]) < 0.05:
                    result = "cleared"
        if result is None and y < sy - 25:
            result = "fell"
        if result is None and t > timeout:
            result = "timeout"
    return {"result": result, "t": round(t, 3), "final": [round(x, 2), round(y, 2), round(z, 2)], "frames": frames}


def reward(stage, out):
    """1 for clearing, minus a little for time; otherwise progress toward the goal (0 to 0.5), and -1 for a kill brick."""
    if out["result"] == "cleared":
        return 1.0 - 0.05 * out["t"]
    if out["result"] == "died_kill":
        return -1.0
    goal = next(p for p in stage["parts"] if p["kind"] == "goal")
    gx, _, gz = goal["position"]
    sx, _, sz = stage["spawn"]
    start = math.hypot(gx - sx, gz - sz)
    fx, _, fz = out["final"]
    return 0.5 * max(0.0, 1 - math.hypot(gx - fx, gz - fz) / max(start, 1e-6))
