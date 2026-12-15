"""Turn Studio bot results into stage solutions and recorded runs, or build the bot's queue.

    python -I practice/import_studio.py --queue <queue.json>     write the queue of stages to solve
    python -I practice/import_studio.py <inbox folder>           import results posted by studio/run_queue.lua

Import writes:
    practice/stages/<split>/<id>.json    adds "solution" per rig (params, inputs, success rate, plan)
    practice/runs/<split>/<id>__<rig>.jsonl   one recorded run per line, successes and failures,
                                              each failure labelled with a cause
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
STAGES = ROOT / "practice" / "stages"
RUNS = ROOT / "practice" / "runs"
MEASURED = json.loads((ROOT / "data" / "measured.json").read_text(encoding="utf-8"))
FRAME_KEYS = ["t", "x", "y", "z", "move_x", "move_z", "jump", "state"]


def load_stages():
    return {p.stem: (p, json.loads(p.read_text(encoding="utf-8"))) for p in STAGES.glob("*/*.json")}


def write_queue(path):
    items = []
    for _, (p, s) in sorted(load_stages().items()):
        for rig in (["R15", "R6"] if s["split"] == "train" else ["R15"]):
            items.append({"rig": rig, "json": json.dumps({k: v for k, v in s.items() if k != "solution"}, separators=(",", ":"))})
    pathlib.Path(path).write_text(json.dumps(items, separators=(",", ":")), encoding="utf-8")
    print(f"{len(items)} queue items")


def goal_box(stage):
    g = next(p for p in stage["parts"] if p["kind"] == "goal")
    (sx, sy, sz), (px, py, pz) = g["size"], g["position"]
    return {"x0": px - sx / 2, "x1": px + sx / 2, "z0": pz - sz / 2, "z1": pz + sz / 2, "top": py + sy / 2}


def jump_frame(frames):
    return next((f for f in frames if f[6] == 1), None)


def failure_cause(stage, rig, run, solution_params):
    """Label why a failed run failed, from its frames (heuristics, written into the run as 'cause_method')."""
    fr = run["frames"]
    if run["result"] == "died_kill":
        return "touched a kill brick"
    if run["result"] == "timeout":
        return "did not reach the goal in time (stuck against a wall or a ledge)"
    g = goal_box(stage)
    jf = jump_frame(fr)
    latest = MEASURED[f"latest_jump_past_edge_{rig.lower()}"]["value"]
    if stage.get("jump") is not False:
        if jf is None:
            return "never jumped"
        jumped = any(f[7] == "Jumping" for f in fr)
        if not jumped and jf[3] > latest - 0.1:
            return "jumped too late: walked off the edge before the jump started"
        if solution_params and jf[3] < solution_params["off"] - 1.0:
            return "jumped too early: took off well before the edge"
    max_z = max(f[3] for f in fr)
    end = fr[-1]
    if g["x0"] <= end[1] <= g["x1"] and end[3] > g["z1"]:
        return "overshot the landing"
    if max_z < g["z0"]:
        return "fell short of the landing"
    if not (g["x0"] - 1 <= end[1] <= g["x1"] + 1):
        return "steered off to the side of the landing"
    hip = fr[0][2] - 1  # root height above the feet at the start (start platform top is y = 1)
    cross = next((f for f in fr if f[3] >= g["z0"] and g["x0"] - 1 <= f[1] <= g["x1"] + 1), None)
    if cross and cross[2] - hip < g["top"] - 0.5:
        return "too low: reached the landing below its top and slid off its side"
    return "touched the landing but slipped off its edge"


def as_run(stage, rig, raw, kind, solution_params):
    run = {"stage": stage["id"], "split": stage["split"], "obstacle": stage["obstacle"], "rig": rig,
           "source": "Roblox Studio bot (studio/bot_bench.lua)", "kind": kind, "result": raw["result"],
           "controller": raw["p"], "frame_keys": FRAME_KEYS, "frames": raw["frames"]}
    if raw["result"] != "cleared":
        run["cause"] = failure_cause(stage, rig, raw, solution_params)
        run["cause_method"] = "rule-based label from the frames (practice/import_studio.py failure_cause)"
    return run


def inputs_from_frames(frames):
    """Compress frames to input changes: [t, move_x, move_z, jump]."""
    out, last = [], None
    for f in frames:
        key = (f[4], f[5], f[6])
        if key != last or f[6]:
            out.append([f[0], f[4], f[5], f[6]])
            last = key
    return out


def import_inbox(inbox):
    stages = load_stages()
    n_sol = n_runs = 0
    for p in sorted(pathlib.Path(inbox).glob("*result*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        if d["id"] not in stages or not d.get("ok"):
            continue
        spath, s = stages[d["id"]]
        r, rig = d["result"], d["rig"]
        sol = s.setdefault("solution", {})
        params = r.get("params")
        if r.get("elite_count", 0) > 0:
            sol[rig] = {"solved": True, "verified_in": "Roblox Studio bot, 2026-12-15",
                        "replay_cleared": r.get("solved", False),
                        "success_rate_with_small_errors": r.get("success_rate_nearby"),
                        "success_rate_note": "share of 20 replays with small random changes to timing and steering that still cleared",
                        "attempts_searched": r.get("tried"), "controller": params,
                        "inputs": inputs_from_frames(r.get("frames", [])), "input_keys": ["t", "move_x", "move_z", "jump"],
                        "duration": r["frames"][-1][0] if r.get("frames") else None}
            n_sol += 1
        else:
            sol[rig] = {"solved": False, "verified_in": "Roblox Studio bot, 2026-12-15", "attempts_searched": r.get("tried"),
                        "note": "The bot found no inputs that clear this stage with default physics. It may be impossible, or need a technique the bot does not use."}
        spath.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        runs = []
        if r.get("elite_count", 0) > 0 and r.get("frames"):
            runs.append(as_run(s, rig, {"result": "cleared" if r.get("solved") else "replay_failed", "p": params, "frames": r["frames"]}, "solution", params))
            if not r.get("solved"):
                runs[-1]["result"] = "fell"
                runs[-1]["cause"] = failure_cause(s, rig, {"result": "fell", "frames": r["frames"]}, params)
                runs[-1]["cause_method"] = "rule-based label from the frames (practice/import_studio.py failure_cause)"
        for k in ("ok", "fail"):
            for raw in (r.get("runs") or {}).get(k, []) or []:
                runs.append(as_run(s, rig, raw, "search_success" if k == "ok" else "search_failure", params))
        if runs:
            out = RUNS / s["split"] / f"{s['id']}__{rig}.jsonl"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in runs), encoding="utf-8", newline="\n")
            n_runs += len(runs)
    print(f"imported {n_sol} solutions, {n_runs} recorded runs")


if __name__ == "__main__":
    if sys.argv[1] == "--queue":
        write_queue(sys.argv[2])
    else:
        import_inbox(sys.argv[1])
