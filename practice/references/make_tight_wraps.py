"""One command, about 100 seconds for all nine: solve the tight 1-9 stud wraps, render them, join them into one MP4.

    python -I practice/references/make_tight_wraps.py <work folder> <out.mp4> [first] [last]

Steps and where the time goes (measured, 9 clips, 807 video frames):
- hug_wrap.py solves every wall with a numpy cross-entropy search: about 15 s.
- Blender renders the clips in three long-lived processes (animate_many.py) at below-normal priority, 2 threads each: about 70 s.
  Speed-ups: 4 anti-aliasing samples (REF_SAMPLES), each clip keyed and rendered in one animation call instead of
  one call per frame, the fast look (Standard colour instead of AgX, no bloom or ambient occlusion: half the time
  per clip), frames saved as uncompressed PNG (saving was most of each frame's time), and the identical
  idle and landing-hold frames rendered once and copied.
- make_video.py adds captions and the key HUD and pipes raw pixels straight into ffmpeg: about 12 s.
REF_ENGINE=fast switches to Workbench (flat studio light): only about 25% faster and darker, so Eevee stays default.
"""
import os
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.1\blender.exe"
LANES = 3
LOW = 0x00004000          # BELOW_NORMAL_PRIORITY_CLASS (Windows)


def main(work, out, first=1, last=9):
    work, t0 = pathlib.Path(work), time.time()
    paths, frames = work / "paths", work / "frames"
    subprocess.run([sys.executable, "-I", str(HERE / "hug_wrap.py"), str(paths), str(first), str(last)], check=True)
    print(f"solved in {time.time() - t0:.0f} s")
    env = dict(os.environ, REF_SAMPLES=os.environ.get("REF_SAMPLES", "4"))
    flags = {"creationflags": LOW} if os.name == "nt" else {}
    todo = sorted(paths.glob("path_*.json"))
    for p in todo:
        dest = frames / ("v" + p.stem.split("_")[1])
        dest.mkdir(parents=True, exist_ok=True)
        for old in dest.glob("frame_*.png"):
            old.unlink()
    # One Blender process per lane renders a whole group of clips (animate_many.py), so Blender starts LANES times
    # instead of once per clip.
    groups = [todo[i::LANES] for i in range(LANES)]
    running = []
    for k, g in enumerate(g for g in groups if g):
        log = open(frames / f"lane{k}.log", "w")
        running.append(subprocess.Popen([BLENDER, "-b", "-t", "2", "--python", str(HERE / "animate_many.py"), "--",
                                         str(frames)] + [str(p) for p in g],
                                        stdout=log, stderr=subprocess.STDOUT, env=env, **flags))
    for r in running:
        r.wait()
    print(f"rendered in {time.time() - t0:.0f} s")
    subprocess.run([sys.executable, "-I", str(HERE / "make_video.py"), str(frames), str(out)], check=True, **flags)
    print(f"done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *(int(a) for a in sys.argv[3:]))
