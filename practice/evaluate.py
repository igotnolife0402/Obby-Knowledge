"""Measure progress on the practice stages, and check the simulator against Studio.

    python -I practice/evaluate.py results.jsonl      score an AI's attempts on the test stages
    python -I practice/evaluate.py --sim-agreement    how often practice/sim.py agrees with Studio runs
    python -I practice/evaluate.py --fit-sim          refit the simulator's landing margin on the Studio runs
    python -I practice/evaluate.py --baseline         score the bot's own Studio solutions as a reference

results.jsonl: one line per attempt, {"stage": id, "rig": "R15", "result": "cleared"|"fell"|"died_kill"|"timeout",
"time": seconds (optional)}. Several attempts per stage are expected; deaths before the first clear count.

Reported per obstacle and overall, on the test split by default (--split train to use train):
    clear rate        stages cleared at least once / stages attempted
    first-try rate    stages cleared on the first attempt
    deaths per clear  failed attempts before the first clear, averaged over cleared stages
    time vs bot       average of your clear time / the bot's solution time, where both exist
"""
import collections
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "practice"))


def stages(split=None):
    out = {}
    for p in (ROOT / "practice" / "stages").glob("*/*.json"):
        s = json.loads(p.read_text(encoding="utf-8"))
        if split is None or s["split"] == split:
            out[s["id"]] = s
    return out


def recorded_runs():
    for p in (ROOT / "practice" / "runs").glob("*/*.jsonl"):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                yield json.loads(line)


def score(results_path, split):
    st = stages(split)
    attempts = collections.defaultdict(list)
    for line in pathlib.Path(results_path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            a = json.loads(line)
            if a["stage"] in st:
                attempts[(a["stage"], a.get("rig", "R15"))].append(a)
    per = collections.defaultdict(lambda: {"stages": 0, "cleared": 0, "first": 0, "deaths": [], "time_ratio": []})
    for (sid, rig), tries in attempts.items():
        ob = st[sid]["obstacle"]
        for key in (ob, "ALL"):
            r = per[key]
            r["stages"] += 1
            idx = next((i for i, a in enumerate(tries) if a["result"] == "cleared"), None)
            if idx is not None:
                r["cleared"] += 1
                r["first"] += idx == 0
                r["deaths"].append(idx)
                sol = st[sid].get("solution", {}).get(rig, {})
                if sol.get("duration") and tries[idx].get("time"):
                    r["time_ratio"].append(tries[idx]["time"] / sol["duration"])
    missing = [s for s in st if not any(k[0] == s for k in attempts)]
    print(f"{split} split: {len(st)} stages, {len(attempts)} attempted, {len(missing)} not attempted")
    for key in sorted(per, key=lambda k: (k == "ALL", k)):
        r = per[key]
        avg = lambda xs: f"{sum(xs) / len(xs):.2f}" if xs else "-"
        print(f"{key:28} clear {r['cleared']}/{r['stages']}  first-try {r['first']}/{r['stages']}  "
              f"deaths/clear {avg(r['deaths'])}  time vs bot {avg(r['time_ratio'])}")


def agreement(verbose=True):
    import sim
    agree = total = 0
    by = collections.Counter()
    st = stages()
    for r in recorded_runs():
        if r["rig"] != sim.RIG or r["stage"] not in st:
            continue
        o = sim.simulate(st[r["stage"]], r["controller"])
        ok = (o["result"] == "cleared") == (r["result"] == "cleared")
        agree += ok
        total += 1
        if not ok:
            by[st[r["stage"]]["obstacle"]] += 1
    if verbose:
        print(f"simulator agrees with Studio on {agree}/{total} {sim.RIG} runs ({100 * agree / max(total, 1):.0f}%)")
        for k, v in by.most_common():
            print(f"  disagreements on {k}: {v}")
    return agree, total


def fit():
    import sim
    best = None
    for margin in [i * 0.125 for i in range(0, 17)]:
        sim.LAND = margin
        a, t = agreement(verbose=False)
        print(f"landing margin {margin:.3f}: {a}/{t}")
        if best is None or a > best[1]:
            best = (margin, a, t)
    p = ROOT / "data" / "measured.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["sim_landing_margin"]["value"] = best[0]
    d["sim_landing_margin"]["fit"] = f"{best[1]}/{best[2]} {sim.RIG} runs agree"
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"best landing margin {best[0]} ({best[1]}/{best[2]}), saved to data/measured.json")


def baseline(split):
    st = stages(split)
    per = collections.defaultdict(lambda: [0, 0])
    for s in st.values():
        sol = s.get("solution", {}).get("R15")
        if sol is None:
            continue
        for key in (s["obstacle"], "ALL"):
            per[key][1] += 1
            per[key][0] += bool(sol.get("solved"))
    print(f"Studio bot on the {split} split (R15): stages it found a solution for")
    for key in sorted(per, key=lambda k: (k == "ALL", k)):
        print(f"{key:28} {per[key][0]}/{per[key][1]}")


if __name__ == "__main__":
    args = sys.argv[1:]
    split = "test"
    if "--split" in args:
        split = args[args.index("--split") + 1]
    if "--sim-agreement" in args:
        agreement()
    elif "--fit-sim" in args:
        fit()
    elif "--baseline" in args:
        baseline(split)
    else:
        score(args[0], split)
