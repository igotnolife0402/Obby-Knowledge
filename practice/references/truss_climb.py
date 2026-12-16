"""Truss jump and climb runs for the obby_blocks.py "truss" template, swept from 1 to the maximum gap.

    python -I practice/references/truss_climb.py <out folder> [truss] [first] [last] [slider=value ...] [--step=S] [--sweep=slider]

Same command line and path_NN.json output as hug_wrap.py, so make_batch.py runs it for any template whose
"solver" is truss_climb.py. The template's slider (the gap between the platform and the truss) goes up from first
until the character can no longer reach the truss.

The run (hold W, no shift lock, facing the truss):
- Run straight at the truss at WalkSpeed 16.
- If the body reaches the truss while still on the platform (a small gap), it walks into it and starts climbing.
- Otherwise jump on the last moment the platform still holds you (the end of the platform: the longest reach) and
  fly at the truss; it is grabbed as soon as the body's front reaches the truss face while the torso is level with
  some of the truss (Roblox climbs when a climbable part is right in front of the character).
- Climb at 70% of WalkSpeed (11.2 studs/s, Roblox's documented climb speed) until the feet are level with the
  platform on top, then walk off the top onto it.
It fails when the body drops below the truss's bottom before reaching it. No search is needed: the best run is the
straight one, jumping at the last moment.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import obby_blocks as OB  # noqa: E402
import sim  # noqa: E402

DT = 1 / 240
CLIMB = 0.7 * sim.WALK          # Roblox: Humanoids climb at 70% of WalkSpeed
HALF_D = 0.5                    # half the body's depth (torso 1 deep), the front faces the truss
SPAWN_Z = -5.0
TORSO = 0.0                     # the torso centre is the root; the grab needs it within the truss's height


def run(d):
    """Simulate the run. Returns (reached, frames, miss)."""
    parts = {p["kind"]: p for p in d["parts"]}
    start, truss, top = next(p for p in d["parts"] if p["name"] == "start"), parts["truss"], parts["goal"]
    s_top = start["position"][1] + start["size"][1] / 2
    s_end = start["position"][2] + start["size"][2] / 2
    tz0 = truss["position"][2] - truss["size"][2] / 2
    t_bot = truss["position"][1] - truss["size"][1] / 2
    t_top = top["position"][1] + top["size"][1] / 2
    x = truss["position"][0]
    z, y, vy = SPAWN_Z, s_top + sim.BODY_DOWN, 0.0
    state, frames, t, k, jump_k = "Running", [], 0.0, 0, None
    walk_off = None
    while t < 6:
        if state == "Running" and walk_off is not None:   # on top: walk off the truss onto the platform
            z += sim.WALK * DT
            if z - walk_off >= 2.5:
                frames.append([round(t, 3), x, round(y, 3), round(z, 3), 0.0, 1.0, 0, "Running"])
                return True, frames, 0.0
        elif state == "Running":
            nz = z + sim.WALK * DT
            if nz + HALF_D >= tz0:                       # walked into the truss: climb
                z, state = tz0 - HALF_D, "Climbing"
            elif nz > s_end + sim.SUPPORT:                # last moment the platform holds you: jump
                state, vy, jump_k, z = "Jumping", sim.V_JUMP, k, nz
            else:
                z = nz
        elif state in ("Jumping", "Freefall"):
            z += sim.WALK * DT
            vy -= sim.GRAVITY * DT
            y += vy * DT
            state = "Jumping" if vy > 0 else "Freefall"
            if z + HALF_D >= tz0:
                if y + TORSO >= t_bot:                    # torso level with the truss: grab it
                    z, state, vy = tz0 - HALF_D, "Climbing", 0.0
                else:
                    return False, frames, t_bot - y
            elif y + TORSO < t_bot:                       # dropped below the truss before reaching it
                return False, frames, tz0 - (z + HALF_D)
        elif state == "Climbing":
            y += CLIMB * DT
            if y - sim.BODY_DOWN >= t_top:                # feet level with the top: step off onto the platform
                y, state, walk_off = t_top + sim.BODY_DOWN, "Running", z
        if k % 4 == 0:
            frames.append([round(t, 3), x, round(y, 3), round(z, 3), 0.0, 1.0,
                           int(jump_k is not None and k - jump_k < 4), state])
        t, k = t + DT, k + 1
    return False, frames, 99.0


def main(out, template="truss", fixed=None, first=1, last=None, step=1.0, sweep=None):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    slide = sweep or OB.TEMPLATES[template]["slide"]   # --sweep=<slider> sweeps any slider
    if not sweep and not OB.TEMPLATES[template].get("sweep", True):     # a simple move: one clip, no sweep
        first = last = OB.TEMPLATES[template]["value"]
    v, best = first, None
    while last is None or v <= last + 1e-9:
        d = OB.stage(template, {**(fixed or {}), slide: v}, n=int(round(v * 100)) if step < 1 else int(v))
        ok, frames, miss = run(d)
        if not ok:
            print(f"{slide}={v:g}: cannot reach the truss (short by {miss:.2f}); the maximum is "
                  f"{'none' if best is None else f'{best:g}'}")
            break
        top = next(p for p in d["parts"] if p["kind"] == "goal")
        d.update({"frames": frames, "frame_keys": ["t", "x", "y", "z", "move_x", "move_z", "jump", "state"],
                  "root_to_feet": sim.BODY_DOWN, "exact_facing": True, "controller": {"key": "W", "jump": "last moment"},
                  "success_rate_with_small_errors": 1.0, "w": 2,
                  "lava_center": [top["position"][0], top["position"][2] / 2],
                  "physics_used": {"walk_speed": sim.WALK, "gravity": sim.GRAVITY, "jump_height_rise": sim.RISE,
                                   "climb_speed": CLIMB}})
        (out / f"path_{d['n']:02d}.json").write_text(json.dumps(d), encoding="utf-8")
        grabbed = next((f for f in frames if f[7] == "Climbing"), None)
        how = "walks into it" if not any(f[7] in ("Jumping", "Freefall") for f in frames) else \
            f"grabs it {grabbed[2] - sim.BODY_DOWN - 1:+.1f} studs from the start's height"
        print(f"{slide}={v:g}: reaches the truss and {how}, on top at t={frames[-1][0]:.2f} s")
        best, v = v, round(v + step, 6)
        if v > 40:
            break


if __name__ == "__main__":
    args = sys.argv[1:]
    out, rest = args[0], args[1:]
    template, nums, fixed, step = "truss", [], {}, 1.0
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
