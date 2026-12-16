"""Mass practice data: thousands of stages solved in the simulator, with labelled failed attempts.

    python -I practice/sim_practice.py [workers]   (default 2 low-priority workers, about 8 minutes)

The Studio bot (studio/) gives a small amount of ground truth. This script gives volume: it builds every
obstacle over a fine grid of sizes, solves each stage in practice/sim.py with a random search, measures
how forgiving the solution is, and keeps failed attempts labelled with their cause
(practice/import_studio.py failure_cause). Output:

    practice/sim_data/sim_stages.jsonl.gz   one line per stage: layout, solution, robustness, runs

scripts/build.py turns it into dist/obby_sim_practice.jsonl chat rows (solve a stage, diagnose a failed
attempt, say honestly when no solution was found).

Everything here is SIMULATED (R15, default physics). The simulator agrees with Studio on about 85% of
recorded runs (data/measured.json sim_landing_margin), so treat it as plentiful but approximate; the
Studio-verified stages in practice/stages are the ground truth. Stages with the same sizes as a test
stage are left out, so the held-out test set stays unseen.
"""
import gzip
import json
import math
import pathlib
import random
import sys
from multiprocessing import Pool

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generate_stages as G  # noqa: E402
import sim  # noqa: E402
from import_studio import failure_cause, inputs_from_frames  # noqa: E402

OUT = HERE / "sim_data" / "sim_stages.jsonl.gz"
SAMPLES = 160          # first random search round
REFINE = 100           # second round around the best attempts when nothing cleared
ROBUST_REPLAYS = 20
NOISE = {"dx": 0.15, "off": 0.3, "a0": 0.05, "a1": 0.06, "a2": 0.06, "a3": 0.06, "t1": 0.03, "t2": 0.03}
FRAME_STEP = 4         # keep every 4th control frame (15 per second) plus the jump frame


def grid(a, b, step):
    return G.frange(a, b, step)


def all_stages():
    """Every obstacle over a grid of sizes; ids carry every size so they are unique."""
    def tag(s, prefix, vals):
        s["id"] = "sim_" + prefix + "_" + "_".join(f"{v:g}" for v in vals)
        return s
    st = []
    st += [tag(G.long_jump(g), "long_jump", [g]) for g in grid(4, 13.5, 0.1)]
    st += [tag(G.jump_up(h, g), "jump_up", [h, g]) for h in grid(2, 10.5, 0.25) for g in grid(0, 4, 0.5)]
    st += [tag(G.jump_down(d, g), "jump_down", [d, g]) for d in grid(2, 30, 1) for g in grid(4, 14, 0.5)]
    st += [tag(G.wraparound(w), "wraparound", [w]) for w in grid(1, 9.5, 0.1)]
    st += [tag(G.wraparound(w, s), "stickout", [s, w]) for s in grid(0.25, 4, 0.25) for w in (0.5, 1, 1.5, 2, 3)]
    st += [tag(G.headhitter(c, g), "headhitter", [c, g]) for c in grid(5, 10, 0.25) for g in grid(3, 10, 0.5)]
    st += [tag(G.precision(s, g), "precision", [s, g]) for s in grid(0.5, 4, 0.5) for g in grid(3, 11, 0.5)]
    st += [tag(G.tightrope(w, L), "tightrope", [w, L]) for w in grid(0.25, 3, 0.25) for L in grid(8, 32, 4)]
    st += [tag(G.hurdle(h), "hurdle", [h]) for h in grid(0.5, 8, 0.1)]
    st += [tag(G.corner(x, g), "corner", [x, g]) for x in grid(1, 10, 0.5) for g in grid(1, 8, 0.5)]
    test = {(s["obstacle"], json.dumps(s["params"], sort_keys=True))
            for p in (HERE / "stages" / "test").glob("*.json") for s in [json.loads(p.read_text(encoding="utf-8"))]}
    keep = [s for s in st if (s["obstacle"], json.dumps(s["params"], sort_keys=True)) not in test]
    for s in keep:
        s["split"] = "sim"
    return keep


def sample(rng, bounds):
    return {k: rng.uniform(lo, hi) for k, (lo, hi) in bounds.items()}


def jitter(rng, p, scale=1.0):
    q = dict(p)
    for k, n in NOISE.items():
        if k in q:
            q[k] += rng.gauss(0, n * scale)
    for k in ("t1", "t2"):
        if k in q:
            q[k] = max(0.0, q[k])
    return q


def thin(frames):
    return [f for i, f in enumerate(frames) if i % FRAME_STEP == 0 or f[6] == 1 or i == len(frames) - 1]


def rnd(p):
    return {k: round(v, 3) for k, v in p.items()}


def solve(s):
    rng = random.Random(s["id"])
    tried = []
    for _ in range(SAMPLES):
        p = sample(rng, s["search"])
        o = sim.simulate(s, p)
        tried.append((sim.reward(s, o), p, o))
    clears = [x for x in tried if x[2]["result"] == "cleared"]
    if not clears:
        best = sorted(tried, key=lambda x: -x[0])[:10]
        for i in range(REFINE):
            p = jitter(rng, best[i % len(best)][1], 2.0)
            o = sim.simulate(s, p)
            tried.append((sim.reward(s, o), p, o))
        clears = [x for x in tried if x[2]["result"] == "cleared"]
    rec = {"stage": {k: v for k, v in s.items() if k not in ("search", "solution")}, "attempts_searched": len(tried)}
    sol_p = None
    if clears:
        def robustness(p, n):
            return sum(sim.simulate(s, jitter(rng, p))["result"] == "cleared" for _ in range(n)) / n
        cands = sorted(clears, key=lambda x: x[2]["t"])[:6]
        scored = sorted(((robustness(c[1], 8), c) for c in cands), key=lambda x: (-x[0], x[1][2]["t"]))
        sol_p = scored[0][1][1]
        run = sim.simulate(s, sol_p, record=True)
        rec["solution"] = {"solved": True, "controller": rnd(sol_p), "time": run["t"],
                           "success_rate_with_small_errors": robustness(sol_p, ROBUST_REPLAYS),
                           "inputs": inputs_from_frames(run["frames"]), "input_keys": ["t", "move_x", "move_z", "jump"],
                           "clear_share_of_random_attempts": round(len(clears) / len(tried), 3)}
        rec["runs"] = [{"kind": "solution", "result": "cleared", "controller": rnd(sol_p), "frames": thin(run["frames"])}]
    else:
        rec["solution"] = {"solved": False}
        rec["runs"] = []
    # failed attempts with distinct causes, nearest to the solution first
    fails = [x for x in tried if x[2]["result"] != "cleared"]
    if sol_p:
        fails.sort(key=lambda x: sum((x[1][k] - sol_p[k]) ** 2 for k in sol_p))
    else:
        fails.sort(key=lambda x: -x[0])
    seen = set()
    for _, p, _ in fails:
        o = sim.simulate(s, p, record=True)
        cause = failure_cause(s, "R15", o, sol_p)
        if cause in seen:
            continue
        seen.add(cause)
        rec["runs"].append({"kind": "failure", "result": o["result"], "cause": cause, "controller": rnd(p), "frames": thin(o["frames"])})
        if len(seen) >= 3:
            break
    return rec


def _low_priority():
    """Run workers at below-normal priority so other programs stay responsive."""
    try:
        import os
        if hasattr(os, "nice"):
            os.nice(10)
        else:
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass


def main():
    stages = all_stages()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    solved = 0
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 2   # kept low so the computer stays usable
    with Pool(workers, initializer=_low_priority) as pool, gzip.open(OUT, "wt", encoding="utf-8", newline="\n") as f:
        for i, rec in enumerate(pool.imap(solve, stages, chunksize=4), 1):
            solved += rec["solution"]["solved"]
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
            if i % 250 == 0:
                print(f"{i}/{len(stages)} stages, {solved} solved", flush=True)
    print(f"done: {len(stages)} stages, {solved} solved -> {OUT.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
