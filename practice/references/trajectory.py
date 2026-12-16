"""Solve each wraparound variation (wrap_variants.py) in the simulator and save the character's path.

    python -I practice/references/trajectory.py <out folder> [variant numbers]

Writes path_NN.json per variant: the variant (parts, looks, settings) plus the simulator's frame-by-frame root
position, input direction and state, so the animation follows real Roblox-tuned movement (practice/sim.py)
instead of a hand-drawn arc. Mirrored variants are solved as right-hand wraps and then flipped.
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
import sim_practice as SP  # noqa: E402
import wrap_variants as WV  # noqa: E402

DEFAULT = {"walk": sim.WALK, "gravity": sim.GRAVITY}


def set_physics(ph):
    sim.WALK = ph.get("walk", DEFAULT["walk"])
    sim.GRAVITY = ph.get("gravity", DEFAULT["gravity"])
    sim.V_JUMP = math.sqrt(2 * sim.GRAVITY * sim.RISE)      # jump height stays the same


def cleared_with_jump(stage, p):
    o = sim.simulate(stage, p, record=True)
    return o["result"] == "cleared" and any(f[6] for f in o["frames"])


def solve_with_jump(stage, n=2500, seed=1):
    """Random search for inputs that clear the stage AND jump (the simulator can sometimes walk round a thin flush
    wall on its edge margins, which is not the technique being shown). Picks the most robust of the first 40."""
    rng = random.Random(seed)
    clears = [p for p in (SP.sample(rng, stage["search"]) for _ in range(n)) if cleared_with_jump(stage, p)]
    if not clears:
        return None, 0.0
    score = lambda p: sum(sim.simulate(stage, SP.jitter(rng, p))["result"] == "cleared" for _ in range(10))  # noqa: E731
    best = max(clears[:40], key=score)
    rate = sum(sim.simulate(stage, SP.jitter(rng, best))["result"] == "cleared" for _ in range(20)) / 20
    return best, rate


def main(out, only=()):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for d in WV.variants():
        if only and d["n"] not in only:
            continue
        set_physics(d["physics"])
        stage = WV.sim_stage(d)
        p, rate = solve_with_jump(stage)
        if p is None:
            print(f"{d['n']:02d} {d['title']}: NO SOLUTION")
            continue
        run = sim.simulate(stage, p, record=True)
        frames = run["frames"]
        if d["mirror"]:
            frames = [[f[0], -f[1], f[2], f[3], -f[4], f[5], f[6], f[7]] for f in frames]
        d.update({"controller": SP.rnd(p), "success_rate_with_small_errors": rate,
                  "frame_keys": ["t", "x", "y", "z", "move_x", "move_z", "jump", "state"], "frames": frames,
                  "root_to_feet": sim.BODY_DOWN, "physics_used": {"walk_speed": sim.WALK, "gravity": sim.GRAVITY, "jump_height_rise": sim.RISE}})
        (out / f"path_{d['n']:02d}.json").write_text(json.dumps(d), encoding="utf-8")
        print(f"{d['n']:02d} {d['title']}: {len(frames)} frames, {run['t']} s, robust {rate:.0%}")
    set_physics({})


if __name__ == "__main__":
    main(sys.argv[1], {int(a) for a in sys.argv[2:]})
