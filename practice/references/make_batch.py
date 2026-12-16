"""Make many reference videos in one batch: every stage runs several jobs at once, and the Blender stage shares a
few long-lived Blender processes between all clips of all videos.

    python -I practice/references/make_batch.py <jobs.json>

jobs.json is a list of jobs, each {"work": folder, "out": video.mp4, "template": "wraparound", "sliders": {...}}.
The template (obby_blocks.py) names the obstacle; hug_wrap.py sweeps its slider from "first" (default 1) up to the
maximum before the run fails, or to "last" if given. "sliders" fixes the other sizes, e.g.
{"template": "stickout", "sliders": {"thick": 2, "long": 24}} is every stickout around a 2-stud, 24-long wall. Stages:
1. Solve: up to LANES solver processes at once (one per job).
2. Render: all clips of all jobs go to BLENDER_LANES Blender processes (animate_many.py; 1 by default, because
   3 at once lagged the owner's whole PC), so Blender starts once for the whole batch.
3. Encode: each video starts encoding (make_video.py) the moment its last clip is rendered, alongside the
   rendering of the other videos, so only the last video's encode adds to the total.
Measured: 9 videos of 3 clips each (27 clips) in about 100 s: solve 16 s, render and encode together 81 s, then
4 s to finish the last video (encoding after rendering took 23 s before it overlapped), with animate_wrap's
fast look (Standard colour, no bloom or ambient occlusion, hard shadows). The same 3 videos one by one took 112 s.
Everything runs at below-normal priority with 2 threads per process, so the machine stays usable.

Speed log (one batch, long_jump 1-12 = 24 race clips, one Blender, measured end to end; keep every change that
made it faster, and try the next ones on the same batch):
    58.9 s  baseline (PNG frames, encoding only after all clips of the video were rendered)
    58.1 s  idle / landing-hold frames are hard links, not copies (half the disk: 1.9 GB -> 1.0 GB of frames)
    49.4 s  each video's encoder starts with Blender and follows it clip by clip (make_video.py --follow)
    40.8 s  frames saved as BMP instead of PNG (same pixels, saving 0.02 -> 0.01 s a frame)
    38.8 s  onion-skin rigs are copies of the main rig, not built again with bpy.ops (setup 0.33 -> 0.18 s a clip)
    36.0 s  3 render samples instead of 4 (looks the same side by side)
  10-video batch (10 jump templates, 134 clips, 4620 frames): 229 s -> 203 s with dither off (invisible)
  tried, no gain: one merged mesh per rig, compositing/sequencer off, 512 shadow cascade, filter size 1
  frames are deleted once their video is encoded (KEEP_FRAMES=1 keeps them): a leftover-frame pile once filled the disk
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import obby_blocks as OB  # noqa: E402
BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.1\blender.exe"
LANES = 3            # solver processes at once (light, a second or two)
BLENDER_LANES = 1    # Blender processes at once: 3 lagged the owner's whole PC, so only one renders at a time
FLAGS = {"creationflags": 0x00004000} if os.name == "nt" else {}   # BELOW_NORMAL_PRIORITY_CLASS


def pool(cmds, lanes=LANES, env=None, logs=None):
    """Run commands with at most `lanes` alive at once; raise if any fails."""
    todo, running = list(enumerate(cmds)), []
    while todo or running:
        while todo and len(running) < lanes:
            i, c = todo.pop(0)
            out = open(logs[i], "w") if logs else None
            running.append((c, subprocess.Popen(c, stdout=out, stderr=subprocess.STDOUT if out else None,
                                                env=env, **FLAGS)))
        time.sleep(0.3)
        for c, r in [x for x in running if x[1].poll() is not None]:
            running.remove((c, r))
            if r.returncode:
                raise SystemExit(f"failed ({r.returncode}): {' '.join(c)}")


def main(jobs_file):
    jobs, t0 = json.load(open(jobs_file, encoding="utf-8")), time.time()
    for j in jobs:
        j["work"] = pathlib.Path(j["work"])
    def solver(j):
        tpl = j.get("template", "wraparound")
        solver_py = OB.TEMPLATES[tpl].get("solver", "hug_wrap.py")       # e.g. truss_climb.py for the truss template
        c = [sys.executable, "-I", str(HERE / solver_py), str(j["work"] / "paths"), tpl,
             ] + ([str(j["first"])] if "first" in j else (["1"] if "last" in j else [])) \
            + ([str(j["last"])] if "last" in j else [])
        return c + [f"{k}={v}" for k, v in j.get("sliders", {}).items()] + j.get("args", [])
    pool([solver(j) for j in jobs])
    print(f"solved {len(jobs)} jobs in {time.time() - t0:.0f} s", flush=True)

    clips = []
    for j in jobs:
        keep = {"v" + p.stem.split("_")[1] for p in (j["work"] / "paths").glob("path_*.json")}
        for old in (j["work"] / "frames").glob("v*") if (j["work"] / "frames").exists() else []:
            if old.is_dir() and old.name not in keep:   # a clip of an earlier run: the encoder would wait for it
                shutil.rmtree(old)
        for p in sorted((j["work"] / "paths").glob("path_*.json")):
            dest = j["work"] / "frames" / ("v" + p.stem.split("_")[1])
            dest.mkdir(parents=True, exist_ok=True)
            for old in list(dest.glob("frame_*.*")) + list(dest.glob("frames.json")):
                old.unlink()                     # frames.json is written last, so it marks a finished clip
            clips.append(f"{p}::{dest}")
            j.setdefault("clips", []).append(dest)
    # Clips are in job order and dealt round-robin, so the first job's clips finish first. Each video is encoded
    # as soon as all its clips are rendered, while Blender keeps rendering the rest: encoding is off the critical
    # path except for the last video.
    lanes = [clips[i::BLENDER_LANES] for i in range(BLENDER_LANES) if clips[i::BLENDER_LANES]]
    logdir = jobs[0]["work"]
    env = dict(os.environ, REF_SAMPLES=os.environ.get("REF_SAMPLES", "3"))   # 3 looks the same as 4, 7% faster
    # the clip list goes in a file (@list): a big batch's paths are longer than Windows allows on a command line
    for k, g in enumerate(lanes):
        (logdir / f"batch_lane{k}.txt").write_text("\n".join(g), encoding="utf-8")
    blender = [subprocess.Popen([BLENDER, "-b", "-t", "2", "--python", str(HERE / "animate_many.py"), "--", "-",
                                 "@" + str(logdir / f"batch_lane{k}.txt")],
                                stdout=open(logdir / f"batch_lane{k}.log", "w"), stderr=subprocess.STDOUT, env=env, **FLAGS)
               for k, g in enumerate(lanes)]
    # every video's encoder starts now and follows the rendering clip by clip (make_video.py --follow), so even a
    # one-video batch encodes while Blender renders; only the last clip's encode is left after rendering
    waiting, encoding, t_render = [], [], None
    for j in jobs:
        e = subprocess.Popen([sys.executable, "-I", str(HERE / "make_video.py"), str(j["work"] / "frames"),
                              str(j["out"]), "--follow"], **FLAGS)
        e.job = j
        encoding.append(e)
    while waiting or encoding:
        if any(not all((c / "frames.json").exists() for c in j["clips"]) for j in jobs) \
                and all(b.poll() is not None for b in blender):
            for e in encoding:
                e.kill()
            raise SystemExit(f"Blender stopped before every clip was rendered: see {logdir}/batch_lane*.log")
        if t_render is None and all(b.poll() is not None for b in blender):
            t_render = time.time() - t0
            print(f"rendered {len(clips)} clips in {t_render:.0f} s", flush=True)
        for e in [e for e in encoding if e.poll() is not None]:
            encoding.remove(e)
            if e.returncode:
                raise SystemExit(f"make_video failed ({e.returncode})")
            if not os.environ.get("KEEP_FRAMES"):     # the video is made: its frames are only disk space now
                for c in e.job["clips"]:
                    for f in c.glob("frame_*.*"):
                        f.unlink()
        time.sleep(0.2)
    print(f"made {len(jobs)} videos in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
