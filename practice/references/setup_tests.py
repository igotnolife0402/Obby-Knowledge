"""Set up and run obstacle tests from one command line: every size is a slider, any slider can be swept.

    python -I practice/references/setup_tests.py list                  every template and the sliders it uses
    python -I practice/references/setup_tests.py list long_jump        one template: its sliders, defaults, meanings
    python -I practice/references/setup_tests.py <templates> [slider settings] [options]

<templates>     one template, several joined by commas (long_jump,hurdle_jump), or "all"
slider settings (any slider the template uses; see "list"):
    land_d=3            fixed value
    land_d=2,4,6        one test (video) per value
    land_d=2..6         one test per whole number from 2 to 6 (2..6:0.5 for steps of 0.5)
    Several lists make every combination: start_d=4,8 land_d=2,6 is 4 tests.
options:
    --sweep=SLIDER          the slider each test sweeps from 1 up to the maximum before it fails (default: the
                            template's own, e.g. gap for long_jump). --sweep=land_d=1..8 gives the range.
    --step=S                sweep step (default 1)
    --render                also render the videos (one Blender at a time, make_batch.py); without it the tests
                            are only solved, which takes seconds and prints each test's maximum
    --out=FOLDER            where the tests go (default: a new folder under the system temp folder)

Examples:
    setup_tests.py long_jump start_d=2,4,6,8                    does a short run-up shorten the longest jump?
    setup_tests.py long_jump --sweep=land_d=1..6 gap=10         smallest landing a 10-stud jump still makes
    setup_tests.py wraparound thick=1..4 long=8,16,24            every wrap size for 4 wall thicknesses, 3 lengths
    setup_tests.py hurdle_jump hurdle_t=1,2,3 --render          hurdle heights for 3 bar thicknesses, as videos
    setup_tests.py all                                          every template at its defaults

Each test is one job of make_batch.py (jobs.json is written in the out folder, so a run can be re-rendered later
with make_batch.py). The summary prints one line per test with its maximum (for the race solver, hop_run.py, both
the sideways and the forward maximum).
"""
import itertools
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import obby_blocks as OB  # noqa: E402

SOLVE_LANES = 2          # solver processes at once (each takes a second or two); kept low so the PC stays usable
FLAGS = {"creationflags": 0x00004000} if os.name == "nt" else {}   # below-normal priority


def values(text):
    """"3" -> [3]; "2,4,6" -> [2, 4, 6]; "2..6" -> [2..6 by 1]; "2..6:0.5" -> by 0.5."""
    out = []
    for piece in text.split(","):
        m = re.fullmatch(r"(-?[\d.]+)\.\.(-?[\d.]+)(?::([\d.]+))?", piece)
        if m:
            a, b, st = float(m.group(1)), float(m.group(2)), float(m.group(3) or 1)
            v = a
            while v <= b + 1e-9:
                out.append(OB._num(f"{round(v, 6):g}"))
                v += st
        else:
            out.append(OB._num(piece))
    return out


def show(template=None):
    if template is None:
        for name, t in OB.TEMPLATES.items():
            kind = f"sweeps {t['slide']}" if t.get("sweep", True) else f"one clip ({t['slide']}={t['value']})"
            print(f"{name:16s} {kind:22s} sliders: {', '.join(OB.uses(name))}")
        print("\nall sliders:")
        for k, (_, what) in OB.SLIDER_HELP.items():
            print(f"  {k:10s} default {OB.SLIDERS[k]:<5g} {what}")
        return
    base = OB.defaults(template)
    t = OB.TEMPLATES[template]
    print(f"{template}: {t['title']}  (solver {t.get('solver', 'hug_wrap.py')}, sweeps {t['slide']})")
    print("blocks:\n  " + t["blocks"].replace("\n", "\n  "))
    print("sliders:")
    for k in OB.uses(template):
        print(f"  {k:10s} default {base[k]:<5g} {OB.SLIDER_HELP[k][1]}")


def plan(templates, settings, sweep, step):
    """Jobs for make_batch.py: every combination of the multi-value sliders, per template."""
    jobs = []
    for tpl in templates:
        used = set(OB.uses(tpl))
        mine = {k: v for k, v in settings.items() if k in used}
        skipped = sorted(set(settings) - used)
        if skipped:
            print(f"{tpl}: does not use {', '.join(skipped)} (ignored)")
        sw_name, sw_range = (sweep or (None, None))
        if sw_name and sw_name not in used:
            print(f"{tpl}: does not use {sw_name}, so it cannot sweep it (skipped)")
            continue
        slide = sw_name or OB.TEMPLATES[tpl]["slide"]
        if slide in mine and OB.TEMPLATES[tpl].get("sweep", True) or sw_name and sw_name in mine:
            # values given for the slider the test sweeps: they set the sweep's range instead (thick=1..4 on a
            # wraparound sweeps thickness 1 to 4)
            vals = mine.pop(slide)
            sw_range = sw_range or [min(vals), max(vals)]
        keys = list(mine)
        for combo in itertools.product(*(mine[k] for k in keys)):
            fixed = dict(zip(keys, combo))
            name = tpl + "".join(f"_{k}{v:g}" for k, v in fixed.items()) + (f"_sweep_{sw_name}" if sw_name else "")
            job = {"name": name, "template": tpl, "sliders": fixed, "args": []}
            if sw_name:
                job["args"].append(f"--sweep={sw_name}")
            if step != 1:
                job["args"].append(f"--step={step:g}")
            if sw_range:                       # first..last of the sweep
                job["first"] = sw_range[0]
                if len(sw_range) > 1:
                    job["last"] = sw_range[-1]
            jobs.append(job)
    return jobs


def solve(jobs):
    """Run every job's solver (a few at once), return {name: summary line}."""
    todo, running, result = list(jobs), [], {}
    while todo or running:
        while todo and len(running) < SOLVE_LANES:
            j = todo.pop(0)
            solver = OB.TEMPLATES[j["template"]].get("solver", "hug_wrap.py")
            cmd = [sys.executable, "-I", str(HERE / solver), str(pathlib.Path(j["work"]) / "paths"), j["template"],
                   ] + ([str(j["first"])] if "first" in j else []) + ([str(j["last"])] if "last" in j else []) \
                + [f"{k}={v}" for k, v in j["sliders"].items()] + j["args"]
            running.append((j, subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **FLAGS)))
        time.sleep(0.1)
        for j, p in [r for r in running if r[1].poll() is not None]:
            running.remove((j, p))
            out = p.stdout.read().strip().splitlines()
            score = [ln for ln in out if ln.startswith("SCORE") or "maximum" in ln]
            result[j["name"]] = (score[-1] if score else (out[-1] if out else "no output")) if p.returncode == 0 \
                else f"FAILED: {out[-1] if out else p.returncode}"
    return result


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    if argv[0] == "list":
        show(argv[1] if len(argv) > 1 else None)
        return
    templates = list(OB.TEMPLATES) if argv[0] == "all" else argv[0].split(",")
    for t in templates:
        if t not in OB.TEMPLATES:
            raise SystemExit(f"unknown template {t!r}; templates: {', '.join(OB.TEMPLATES)}")
    settings, sweep, step, render, out = {}, None, 1.0, False, None
    for a in argv[1:]:
        if a.startswith("--sweep="):
            spec = a.split("=", 1)[1]
            name, _, rng = spec.partition("=")
            sweep = (name, values(rng) if rng else None)
        elif a.startswith("--step="):
            step = float(a.split("=", 1)[1])
        elif a == "--render":
            render = True
        elif a.startswith("--out="):
            out = pathlib.Path(a.split("=", 1)[1])
        elif "=" in a:
            k, v = a.split("=", 1)
            if k not in OB.SLIDERS:
                raise SystemExit(f"unknown slider {k!r}; sliders: {', '.join(OB.SLIDERS)}")
            settings[k] = values(v)
        else:
            raise SystemExit(f"cannot read {a!r} (see --help)")
    if sweep and sweep[1]:
        sweep = (sweep[0], [sweep[1][0], sweep[1][-1]])
    out = out or pathlib.Path(tempfile.gettempdir()) / "obby_tests" / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    jobs = plan(templates, settings, sweep, step)
    if not jobs:
        raise SystemExit("no tests to run")
    for j in jobs:
        j["work"] = str(out / j["name"])
        j["out"] = str(out / f"{j['name']}.mp4")
    (out / "jobs.json").write_text(json.dumps(jobs, indent=1), encoding="utf-8")
    t0 = time.time()
    print(f"{len(jobs)} test{'s' if len(jobs) != 1 else ''} in {out}")
    if render:
        subprocess.run([sys.executable, "-I", str(HERE / "make_batch.py"), str(out / "jobs.json")], check=True, **FLAGS)
        print(f"videos: {out}")
    else:
        res = solve(jobs)
        width = max(len(n) for n in res)
        for j in jobs:
            print(f"  {j['name']:{width}s}  {res[j['name']]}")
        print(f"solved in {time.time() - t0:.1f} s (add --render for the videos)")


if __name__ == "__main__":
    main(sys.argv[1:])
