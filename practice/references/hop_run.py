"""General jump-route solver for obby_blocks.py templates built from plat / hurdle / ceiling blocks.

    python -I practice/references/hop_run.py <out folder> [template] [first] [last] [slider=value ...] [--step=S] [--sweep=slider]

Same command line and path_NN.json output as hug_wrap.py (make_batch.py runs it for any template whose "solver" is
hop_run.py). Benchmark templates sweep their slider from 1 up to the maximum before the run fails; simple moves
("sweep": False) make one clip.

The run (sideways in shift lock: hold D with the camera turned 90 degrees, the body side-on to the movement): the route is the template's platforms in order.
For each hop the character runs straight from where it stands toward the centre of the next platform at WalkSpeed:
- If it can walk onto the next platform (touching platforms at the same height), it just walks (tightrope, steps).
- Otherwise it jumps, and lets go of W once it is over the next platform's centre, so it drops onto it instead
  of flying past (Roblox stops air movement quickly without input). The take-off is searched over the
  whole platform at once (air_batch: every walking step's take-off simulated together with numpy), and of the
  take-offs that land, the one nearest the platform's edge wins: that is when a normal player jumps (the owner's
  rule), not out where the body barely still clips the edge. Later than the edge only when the gap needs it, earlier
  only when something (a hurdle) is in the way.
Physics are the dataset simulator's (practice/sim.py, measured in Roblox Studio): WalkSpeed 16, gravity 196.2, the
measured jump rise, standing / jumping up to SUPPORT past an edge, landing up to LAND outside a part's top, and being
carried up a ledge you jump into while the bottom of the torso touches it (feet at most sim.CLIMB below its top). A ceiling stops the jump's rise
when the head reaches it (headhitter). Touching any other part's side, or falling below the route, fails the hop.
"""
import json
import math
import os

import numpy as np
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import obby_blocks as OB  # noqa: E402
import sim  # noqa: E402

DT = 1 / 240
SPAWN_BACK = 4.0            # the run starts this far behind the start platform's far edge


def boxes(parts):
    out = []
    for i, p in enumerate(parts):
        (sx, sy, sz), (px, py, pz) = p["size"], p["position"]
        out.append({"i": i, "kind": p["kind"], "route": p.get("route"), "x0": px - sx / 2, "x1": px + sx / 2,
                    "y0": py - sy / 2, "y1": py + sy / 2, "z0": pz - sz / 2, "z1": pz + sz / 2,
                    "cx": px, "cz": pz})
    return out


def supports(b, x, z, margin):
    return sim._support(b, x, z, margin)


THIN_CLIMB = 2.5            # facing forward, a part thinner than this that the body runs or jumps into is climbed
CLIMB_SPEED = 0.7 * sim.WALK   # Humanoid climbing: 70% of WalkSpeed, 11.2 studs/s
REACH = sim.BODY_HALF_W - sim.BODY_HALF_D   # how much further the hitbox reaches along the movement sideways (0.4)
SIDEWAYS = False             # set per run: shift-lock D/A runs turn the body side-on to the movement


def overlaps(b, x, y, z, ux, uz, shrink=0.02):
    """Body box against a part. The body is 2 studs wide (BODY_HALF_W) and 1.2 deep (BODY_HALF_D); facing forward
    the depth lies along the movement, sideways (shift lock, D held) the width does, so a sideways body reaches
    0.4 studs further ahead and behind: it touches (and is carried up) a ledge sooner."""
    along_z = abs(uz) >= abs(ux)
    wide_on_z = SIDEWAYS == along_z            # which world axis the 2-stud width lies on
    hx = sim.BODY_HALF_D if wide_on_z else sim.BODY_HALF_W
    hz = sim.BODY_HALF_W if wide_on_z else sim.BODY_HALF_D
    return (b["x0"] < x + hx - shrink and x - hx + shrink < b["x1"] and b["z0"] < z + hz - shrink
            and z - hz + shrink < b["z1"] and b["y0"] < y + sim.BODY_UP and y - sim.BODY_DOWN + HIT_BOTTOM < b["y1"])


def climb_reach():
    """How far below a ledge's top the feet may be and still get onto it. Facing forward the body climbs the ledge
    while the bottom half of the torso touches it (sim.CLIMB, 3 studs). Sideways (shift lock) it cannot climb: it has
    to land on the top: the ledge has to pass under its hitbox (HIT_BOTTOM above the feet)."""
    return HIT_BOTTOM if SIDEWAYS else max(sim.CLIMB, HIT_BOTTOM)


# The legs do not collide (Roblox R6: only the torso and head do): the body's hitbox starts HIT_BOTTOM above
# the feet, 0.2 studs under the top of the legs. A part whose top is below that passes under the hitbox, and the
# character lands on it (is stepped up onto it) as long as its root is over the part: landing works with the feet
# up to HIT_BOTTOM below the top. This is the general rule that lets sideways (which cannot climb) still reach ledges
# well above the 7.3-stud jump: its feet only need to come within 1.8 studs of the top.
HIT_BOTTOM = sim.LEGS - 0.2

# Coyote window (measured in Studio, studio/coyote_test.lua, R6 and R15): past the edge the body starts to drop, but the
# Humanoid stays in the Running state, and can still jump, until the root is about 1 stud lower. The latest jump is
# 1.74 studs past the edge facing forward and 2.08 sideways (the wider side-on body stays on the edge longer); by then
# the root has already dropped 0.46 studs, so the jump starts that much lower. DROP_START is where the drop begins,
# fitted so that gravity from there gives the measured 0.46-stud drop at the latest jump.
# R6 (the simulator's rig): forward 2.03 with a 0.72 drop, sideways 2.16 with a 0.52 drop.
TAKEOFF_REACH = {False: sim.m("latest_jump_past_edge_forward_r6"), True: sim.m("latest_jump_past_edge_sideways_r6")}
COYOTE_DROP = {False: sim.m("coyote_late_jump_drop_forward_r6"), True: sim.m("coyote_late_jump_drop_sideways_r6")}
DROP_START = {k: v - sim.WALK * math.sqrt(2 * COYOTE_DROP[k] / sim.GRAVITY) for k, v in TAKEOFF_REACH.items()}
# fps limiter: the player's input is read once per rendered frame, so a jump can only start on a frame. 240 (every
# physics step) is the best case; at 60 or 30 fps the take-off points are 16/60 or 16/30 studs apart
FPS = int(os.environ.get("OBBY_FPS", "240"))


def past_edge(b, x, z):
    """How far the root is outside part b's top (0 while it is over it)."""
    return max(b["x0"] - x, x - b["x1"], b["z0"] - z, z - b["z1"], 0.0)


def sag(b, x, z):
    """How far the root has dropped while still in the coyote window walking off part b."""
    d = past_edge(b, x, z) - DROP_START[SIDEWAYS]
    if d <= 0:
        return 0.0
    t = d / sim.WALK
    return 0.5 * sim.GRAVITY * t * t


def land_margin():
    """How far outside a part's top the root may be and still land, along the movement: the fitted LAND, or the
    body's half length along the movement when that is longer (sideways the 2-wide hitbox is already over the top)."""
    return max(sim.LAND, sim.BODY_HALF_W if SIDEWAYS else sim.BODY_HALF_D)


LAST_CONTACT = -1e9          # highest feet height reached while pressed against the target's face (hop sets it)


def hop(B, cur, tgt, x, y, z, takeoff):
    """One hop from platform cur toward platform tgt. takeoff: distance walked before jumping (None = walk only).
    Returns (result, frames, x, y, z, walked) with result 'landed' | 'walked' | 'fail' | 'blocked:<dist>'."""
    dx, dz = tgt["cx"] - x, tgt["cz"] - z
    L = math.hypot(dx, dz) or 1.0
    ux, uz = dx / L, dz / L
    on, vy, air, walked, frames, k, braking = cur, 0.0, False, 0.0, [], 0, False
    floor = min(b["y1"] for b in B if b["route"] is not None) - 8
    while k < 240 * 6:
        nx, nz = x + ux * sim.WALK * DT, z + uz * sim.WALK * DT
        jumped = False
        if not air:
            if on is tgt:                                 # standing on the next platform: hop done
                return "walked", frames, x, y, z, walked
            feet = y - sim.BODY_DOWN
            same = [b for b in B if b["route"] is not None and abs(b["y1"] - feet) < 1e-6]
            nxt = next((b for b in same if b is not on and supports(b, nx, nz, 0.0)), None)
            # the latest take-off: the end of the coyote window (TAKEOFF_REACH past the edge)
            if nxt is None and past_edge(on, nx, nz) <= TAKEOFF_REACH[SIDEWAYS]:
                nxt = on
            hit = any(overlaps(b, nx, y, nz, ux, uz) for b in B if b not in same and b["kind"] != "ceiling")
            if takeoff is not None and walked >= takeoff - 1e-9:
                air, vy, jumped = True, sim.V_JUMP, True
                y -= sag(on, x, z)                        # a coyote jump starts from where the body has dropped to
            elif nxt is None or hit:
                if takeoff is None:
                    return f"blocked:{walked:.4f}", frames, x, y, z, walked
                air, vy, jumped = True, sim.V_JUMP, True
                y -= sag(on, x, z)
            else:
                on, x, z = nxt, nx, nz
                walked += sim.WALK * DT
        if air:
            # release W once the body is over the target's centre: Roblox stops air movement quickly without input,
            # so the character drops onto the platform instead of flying past it (precision and chain jumps)
            if (tgt["cx"] - x) * ux + (tgt["cz"] - z) * uz <= 0:
                nx, nz, braking = x, z, True
            px, pz = x, z
            x, z = nx, nz
            ny = y + vy * DT
            vy -= sim.GRAVITY * DT
            for b in B:                                   # headhitter: the head stops at a ceiling's underside
                if b["kind"] == "ceiling" and vy > 0 and b["x0"] < x + sim.BODY_HALF_W and x - sim.BODY_HALF_W < b["x1"] \
                        and b["z0"] < z + sim.BODY_HALF_D and z - sim.BODY_HALF_D < b["z1"] and ny + sim.BODY_UP > b["y0"] >= y + sim.BODY_UP - 1e-6:
                    ny, vy = b["y0"] - sim.BODY_UP, 0.0
            landed = None
            if vy < 0:
                for b in B:
                    if b["route"] is not None and ny - sim.BODY_DOWN <= b["y1"] <= ny - sim.BODY_DOWN + HIT_BOTTOM \
                            and supports(b, x, z, land_margin()):
                        landed = b
                        break
            climb = False
            if landed is None:
                for b in B:                               # jumped into a ledge: carried up when the feet are close
                    if overlaps(b, x, ny, z, ux, uz) and b["kind"] != "ceiling":
                        if b is tgt and b["y1"] - (ny - sim.BODY_DOWN) <= climb_reach():
                            landed = b
                        elif b is tgt and not SIDEWAYS and b["y1"] - b["y0"] < THIN_CLIMB \
                                and ny - sim.BODY_DOWN >= b["y0"]:   # grabbed only while the feet are still level with the part
                            landed, climb = b, True       # facing forward into a thin part: grab it and climb up
                        elif not overlaps(b, px, ny, pz, ux, uz):
                            # touched the part's face: in Roblox the body is stopped there but keeps rising or
                            # falling along it while the key is held (each step it tries to move on again), so it
                            # can still be carried up near the top of its jump, after touching the face early
                            x, z = px, pz
                            if b is tgt:
                                global LAST_CONTACT
                                LAST_CONTACT = max(LAST_CONTACT, ny - sim.BODY_DOWN)
                        elif vy > 0:
                            ny, vy = y, 0.0                # head bumped the part's underside: starts falling
                        else:
                            return "fail", frames, x, y, z, walked
            y = ny
            if landed is not None:
                top = landed["y1"] + sim.BODY_DOWN
                if (climb or top - y > 0.3) and frames:
                    # the body touched the ledge's face this step: stay where it was the step before (against the
                    # face, not inside it) while it goes up, so it never clips into the part
                    x, z = frames[-1][0], frames[-1][2]
                if climb:
                    # climb the thin part's face at climbing speed, then step onto its top
                    while y < top:
                        y = min(top, y + CLIMB_SPEED * DT)
                        frames.append((x, y, z, ux, uz, False, "Climbing"))
                    for j in range(1, 13):
                        frames.append((x + ux * sim.WALK * DT * j * 0.5, y, z + uz * sim.WALK * DT * j * 0.5, ux, uz,
                                       False, "Climbing"))
                    x, z = frames[-1][0], frames[-1][2]
                elif landed is tgt and top - y > 0.3:
                    # carried up the ledge's edge (feet below its top): straight up the face for 2/3 of 0.1 s, then
                    # onto the top at walking speed (moving forward while still below the top would go into the part)
                    # sideways it cannot climb: it landed with its feet below the top and is stepped up onto it
                    up = "Climbing" if top - y > HIT_BOTTOM + 1e-6 else "SteppingUp"
                    steps, fwd = 16, 8
                    for j in range(1, steps + 1):
                        frames.append((x, y + (top - y) * j / steps, z, ux, uz, False, up))
                    for j in range(1, fwd + 1):
                        frames.append((x + ux * sim.WALK * DT * j, top, z + uz * sim.WALK * DT * j, ux, uz, False, up))
                    x, z = frames[-1][0], frames[-1][2]
                y = top
                frames.append((x, y, z, ux, uz, False, "Running"))
                return ("landed" if landed is tgt else "fail"), frames, x, y, z, walked
            if y - sim.BODY_DOWN < floor:
                return "fail", frames, x, y, z, walked
        state = "Running" if not air else ("Jumping" if vy > 0 else "Freefall")
        fy = y if air else y - sag(on, x, z)
        frames.append((x, fy, z, 0.0 if braking else ux, 0.0 if braking else uz, jumped, state))
        k += 1
    return "fail", frames, x, y, z, walked


def air_batch(B, tgt, ux, uz, xs, y, zs):
    """Every take-off at once: the air part of hop() for many take-off points (numpy arrays xs, zs at height y),
    all stepped together. Returns a bool array: which take-offs land on tgt. Same rules, in the same order, as hop()."""
    n = len(xs)
    x, z = xs.astype(float).copy(), zs.astype(float).copy()
    yy = np.broadcast_to(np.asarray(y, float), (n,)).copy()
    vy = np.full(n, sim.V_JUMP)
    alive = np.ones(n, bool)
    ok = np.zeros(n, bool)
    floor = min(b["y1"] for b in B if b["route"] is not None) - 8
    along_z = abs(uz) >= abs(ux)
    wide_on_z = SIDEWAYS == along_z
    hx = sim.BODY_HALF_D if wide_on_z else sim.BODY_HALF_W
    hz = sim.BODY_HALF_W if wide_on_z else sim.BODY_HALF_D
    sh = 0.02
    route = [b for b in B if b["route"] is not None]
    ceilings = [b for b in B if b["kind"] == "ceiling"]
    solids = [b for b in B if b["kind"] != "ceiling"]
    mxL, mzL = min(sim.LAND, sim.SUPPORT * 0.55), sim.LAND
    if along_z:
        mzL = land_margin()
    else:
        mxL = land_margin()
    for _ in range(240 * 6):
        if not alive.any():
            break
        moving = (tgt["cx"] - x) * ux + (tgt["cz"] - z) * uz > 0       # W let go over the target's centre
        px, pz = x, z
        x = np.where(moving, x + ux * sim.WALK * DT, x)
        z = np.where(moving, z + uz * sim.WALK * DT, z)
        ny = yy + vy * DT
        vy = vy - sim.GRAVITY * DT
        for b in ceilings:
            hit = ((vy > 0) & (b["x0"] < x + sim.BODY_HALF_W) & (x - sim.BODY_HALF_W < b["x1"]) & (b["z0"] < z + sim.BODY_HALF_D)
                   & (z - sim.BODY_HALF_D < b["z1"]) & (ny + sim.BODY_UP > b["y0"]) & (b["y0"] >= yy + sim.BODY_UP - 1e-6))
            ny = np.where(hit, b["y0"] - sim.BODY_UP, ny)
            vy = np.where(hit, 0.0, vy)
        undecided = alive.copy()
        falling = vy < 0
        for b in route:                                    # landing on a top
            land = (undecided & falling & (ny - sim.BODY_DOWN <= b["y1"]) & (b["y1"] <= ny - sim.BODY_DOWN + HIT_BOTTOM)
                    & (b["x0"] - mxL <= x) & (x <= b["x1"] + mxL) & (b["z0"] - mzL <= z) & (z <= b["z1"] + mzL))
            if b is tgt:
                ok |= land
            undecided &= ~land
            alive &= ~land
        def hits(b, x, z):
            return (undecided & (b["x0"] < x + hx - sh) & (x - hx + sh < b["x1"]) & (b["z0"] < z + hz - sh)
                    & (z - hz + sh < b["z1"]) & (b["y0"] < ny + sim.BODY_UP) & (ny - sim.BODY_DOWN + HIT_BOTTOM < b["y1"]))
        for b in solids:                                   # touching a side: carried up, climbed, or slides along it
            ov = hits(b, x, z)
            if b is tgt:
                good = ov & (b["y1"] - (ny - sim.BODY_DOWN) <= climb_reach())
                if not SIDEWAYS and b["y1"] - b["y0"] < THIN_CLIMB:
                    good |= ov & (ny - sim.BODY_DOWN >= b["y0"])
                ok |= good
                alive &= ~good
                undecided &= ~good
                ov &= ~good
            # stopped by the face (same as hop()): back to the last position, keep moving up or down along it
            back = ov & ~hits(b, px, pz)
            x, z = np.where(back, px, x), np.where(back, pz, z)
            bump = ov & ~back & (vy > 0)                   # head into an underside: stops rising
            ny, vy = np.where(bump, yy, ny), np.where(bump, 0.0, vy)
            dead = ov & ~back & ~bump
            alive &= ~dead
            undecided &= ~dead
        yy = ny
        alive &= ~(yy - sim.BODY_DOWN < floor)
    return ok


def run(d):
    """Whole route. Returns (ok, frames at 60 Hz, note)."""
    global SIDEWAYS
    SIDEWAYS = bool(d.get("shift_lock")) and d.get("key") in ("D", "A")
    B = boxes(d["parts"])
    route = sorted((b for b in B if b["route"] is not None), key=lambda b: b["route"])
    start = route[0]
    # start SPAWN_BACK behind the edge, or on the platform's back end when it is shorter than that
    x, z = start["cx"], start["z1"] - min(SPAWN_BACK, max(0.0, (start["z1"] - start["z0"]) - 0.5))
    y = start["y1"] + sim.BODY_DOWN
    raw = []
    for cur, tgt in zip(route, route[1:]):
        res, fr, nx, ny, nz, walked = hop(B, cur, tgt, x, y, z, None)
        if res == "walked":
            raw += fr
            x, y, z = nx, ny, nz
            continue
        limit = walked                                    # the farthest it can walk before it must jump
        best = None
        # every possible take-off point (each 1/240 s walking step up to the limit) is tried at once; the earliest
        # that lands wins (jump as early as possible while still making it), then hop() replays it for the frames
        dx, dz = tgt["cx"] - x, tgt["cz"] - z
        L = math.hypot(dx, dz) or 1.0
        ux, uz = dx / L, dz / L
        step = sim.WALK / FPS                             # fps limiter: a jump starts only on a frame
        offs = np.arange(int(limit / step + 1e-9) + 1) * step
        sags = np.array([sag(cur, x + ux * o, z + uz * o) for o in offs])
        good = np.flatnonzero(air_batch(B, tgt, ux, uz, x + ux * offs, y - sags, z + uz * offs))
        # when a normal player jumps: at the platform's edge (the root just reaching it), not out where the body
        # barely still clips the edge. Of the take-offs that land, the one nearest that edge wins; past the edge
        # only when the gap needs it, before it when something (a hurdle) is in the way
        on_top = [supports(cur, x + ux * o, z + uz * o, 0.0) for o in offs]
        edge = next((k - 1 for k in range(len(offs)) if not on_top[k]), len(offs) - 1)
        good = sorted(good, key=lambda k: (abs(k - max(edge, 0)), k))
        for k in good[:3]:                                 # replay; the next ones only if rounding disagrees
            res, fr, nx, ny, nz, _ = hop(B, cur, tgt, x, y, z, max(0.0, offs[k] - 1e-6))
            if res == "landed":
                best = (fr, nx, ny, nz)
                break
        ahead = (x + ux * (limit + sim.WALK * DT), z + uz * (limit + sim.WALK * DT))
        if best is None and any(supports(b, *ahead, 0.0) for b in route if abs(b["y1"] - cur["y1"]) < 1e-6):
            # the ground goes on but a wall blocks the body (a slot too narrow): it walks up to the wall and stays
            # stuck against it, still holding the key, instead of jumping
            res, fr, nx, ny, nz, _ = hop(B, cur, tgt, x, y, z, None)
            raw += fr
            end = fr[-1] if fr else (x, y, z, ux, uz, False, "Running")
            raw += [(end[0], end[1], end[2], ux, uz, False, "Running")] * 240
            return False, _sample(raw), f"stuck: too wide to fit toward platform {tgt['route']}"
        if best is None:
            # show the failed attempt as a real try: of all take-offs, the one that gets the feet highest while
            # pressed against the target's face (closest to getting on top), not one that only bumps its head.
            # When no take-off even reaches the target (a gap too wide), the latest take-off, then a drop
            global LAST_CONTACT
            tries = []
            for o in offs[::2]:
                LAST_CONTACT = -1e9
                hop(B, cur, tgt, x, y, z, max(0.0, o - 1e-6))
                if LAST_CONTACT > -1e8:
                    tries.append((o, LAST_CONTACT))
            pick, best_feet = limit, None
            if tries:
                # every take-off that reaches as high (within 0.05 studs) is as good: like a normal player, the
                # one nearest the platform's edge
                best_feet = max(f for _, f in tries)
                pick = min((o for o, f in tries if f >= best_feet - 0.05), key=lambda o: abs(o - offs[max(edge, 0)]))
            res, fr, nx, ny, nz, _ = hop(B, cur, tgt, x, y, z, max(0.0, pick - 1e-6) if best_feet is not None else limit)
            raw += fr
            vy = 0.0
            if fr:
                vy = (fr[-1][1] - fr[-2][1]) / DT if len(fr) > 1 else 0.0
            if res == "fail":
                # the attempt ended by hitting a part (its face or underside): it stops rising there and drops,
                # instead of flying on through the part
                vy = min(vy, 0.0)
            fx, fy, fz, ux, uz = (fr[-1][0], fr[-1][1], fr[-1][2], fr[-1][3], fr[-1][4]) if fr else (x, y, z, 0, 1)
            floor = min(b["y1"] for b in route) - 14
            while fy > floor:
                vy -= sim.GRAVITY * DT
                fy += vy * DT
                raw.append((fx, fy, fz, ux, uz, False, "Freefall"))
            return False, _sample(raw), f"cannot reach platform {tgt['route']}"
        raw += best[0]
        x, y, z = best[1], best[2], best[3]
    return True, _sample(raw), ""


def _sample(raw):
    """60 Hz rows [t, x, y, z, move_x, move_z, jump, state] from the 240 Hz steps."""
    frames, jump_left = [], 0
    for i, (fx, fy, fz, ux, uz, jumped, state) in enumerate(raw):
        jump_left = 4 if jumped else jump_left - 1
        if i % 4 == 0 or i == len(raw) - 1:
            frames.append([round(i * DT, 3), round(fx, 3), round(fy, 3), round(fz, 3), round(ux, 3), round(uz, 3),
                           int(jump_left > 0 or jumped), state])
    return frames


STYLES = {"sideways": {"key": "D", "shift_lock": True},     # shift lock, D held, body side-on to the movement
          "forward": {"key": "W", "shift_lock": False}}    # W held, body faces the movement


def race(d):
    """Run the same stage both ways. Returns {style: (ok, frames, note)} and the winner: the one that makes it,
    and if both do, the faster one (ties go to sideways)."""
    res = {}
    for name, st in STYLES.items():
        res[name] = run({**d, **st})
    def score(n):
        ok, fr, _ = res[n]
        return (ok, -fr[-1][0] if ok else 0, n == "sideways")
    return res, max(res, key=score)


def main(out, template, fixed=None, first=1, last=None, step=1.0, sweep=None):
    """Sweep (or one clip): both styles race the same course in each clip, overlaid without touching each other.
    The sweep goes on while either style still makes it; each style's maximum is printed."""
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("path_*.json"):            # a rerun with fewer clips must not leave the last run's extra clips
        old.unlink()
    t = OB.TEMPLATES[template]
    slide = sweep or t["slide"]                      # --sweep=<slider> sweeps any slider
    if first is None:                                # not given: the template's own range (squeeze sweeps downward)
        first, last0, step0 = t.get("range", (1, None, step))
        last, step = (last if last is not None else last0), (step if step != 1.0 else step0)
    if not sweep and not t.get("sweep", True):
        first = last = t["value"]
    v, best = first, {n: None for n in STYLES}
    idx = 0                                         # sweeps go in whole steps only (the owner: 1-stud increments)
    while last is None or (v <= last + 1e-9 if step > 0 else v >= last - 1e-9):
        # clips are numbered in sweep order (path_01, path_02, ...), so the video plays them in the order tried
        d = OB.stage(template, {**(fixed or {}), slide: v}, n=idx + 1)
        res, win = race(d)
        all_fail = not any(r[0] for r in res.values())
        idx += 1
        for n, r in res.items():
            if r[0]:
                best[n] = v
        lose = next(n for n in STYLES if n != win)
        route = [p for p in d["parts"] if p.get("route") is not None]
        zs = [p["position"][2] for p in route]
        xs = [p["position"][0] for p in route]
        def tag(n):
            ok, fr, _ = res[n]
            return f"{n} {fr[-1][0]:.2f} s" if ok else f"{n} fails"
        # two clips per value, one per point of view (a = sideways, b = forward), padded to the same length so
        # make_video.py can stack them into one frame: each view follows only its own character
        n_pad = max(len(r[1]) for r in res.values())
        for suffix, n in (("a", "sideways"), ("b", "forward")):
            ok, fr, _ = res[n]
            fr = [list(f) for f in fr]
            while len(fr) < n_pad:
                end = fr[-1]
                fr.append([round(end[0] + 1 / 60, 3), end[1], end[2], end[3], 0.0, 0.0, 0,
                           "Landed" if ok else "Freefall"])
            c = {**d, **STYLES[n]}
            c["title"] = (f"{n.upper()}: {d['title']} ("
                          + (f"{fr[-1][0] if False else res[n][1][-1][0]:.2f} s" if ok else "fails")
                          + (", wins)" if n == win and ok else ")"))
            c.update({"frames": fr, "frame_keys": ["t", "x", "y", "z", "move_x", "move_z", "jump", "state"],
                      "style": n, "pov": n, "onion": True,
                      "race": {m: {"ok": r[0], "time": r[1][-1][0] if r[0] else None} for m, r in res.items()},
                      "winner": win, "root_to_feet": sim.BODY_DOWN, "exact_facing": True,
                      "success_rate_with_small_errors": 1.0,
                      "controller": {"key": c["key"], "shift_lock": c["shift_lock"],
                                     "jump": "at the platform edge like a normal player; later only when the gap needs it"},
                      "w": 2, "lava_center": [sum(xs) / len(xs), (min(zs) + max(zs)) / 2],
                      "lava_size": [max(xs) - min(xs) + 80, max(zs) - min(zs) + 80],
                      "physics_used": {"walk_speed": sim.WALK, "gravity": sim.GRAVITY, "jump_height_rise": sim.RISE}})
            (out / f"path_{d['n']:02d}{suffix}.json").write_text(json.dumps(c), encoding="utf-8")
        if all_fail:
            # the first value both fail is rendered too, as the last clip: the video shows where the limit is
            print(f"{slide}={v:g}: both fail; maximum sideways {best['sideways']}, forward {best['forward']}")
            break
        print(f"{slide}={v:g}: winner {win}; {tag('sideways')}, {tag('forward')}")
        v = round(v + step, 6)
        if v > 40 or v <= 0 or (not sweep and not t.get("sweep", True)):
            break
    print(f"SCORE {template}: maximum sideways {best['sideways']}, forward {best['forward']}")


if __name__ == "__main__":
    args = sys.argv[1:]
    out, rest = args[0], args[1:]
    template, nums, fixed, step = "long_jump", [], {}, 1.0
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
    main(out, template, fixed, nums[0] if nums else None, nums[1] if len(nums) > 1 else None, step, sweep)
