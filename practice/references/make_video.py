"""Join every rendered variation into ONE MP4, one after another, with a caption and key overlay on each frame.

    python -I practice/references/make_video.py <folder of vNN frame folders> <out.mp4> [fps]

fps 30 (default) plays in real time: animate_wrap.py renders every other 60-per-second simulator frame, so
the character moves at its true WalkSpeed (16 studs per second). A .txt description is written beside it.
"""
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from PIL import Image  # noqa: E402

import make_flipbook as MF  # noqa: E402


def main(root, out, fps=30, follow=False):
    """follow: the clips are still being rendered (make_batch.py starts this with Blender): every clip folder already
    exists, and each one is encoded as soon as its frames.json appears, so encoding runs alongside the rendering."""
    root, out = pathlib.Path(root), pathlib.Path(out)
    dirs = sorted(p for p in root.iterdir() if p.is_dir() and (follow or (p / "frames.json").exists()))
    # race clips come as pairs vNNa (sideways view) + vNNb (forward view) of the same length: stacked into one frame,
    # sideways on top, each half with its own caption and key overlay
    groups = []
    for d in dirs:
        if d.name.endswith("b") and groups and groups[-1][0].name == d.name[:-1] + "a":
            groups[-1].append(d)
        else:
            groups.append([d])
    lines, n, enc = [], 0, None

    def picture(d, fr, still):
        if fr["phase"] == "move":
            return Image.open(MF.frame_file(d, fr['frame']))
        if fr["phase"] not in still:             # idle and landing-hold frames are copies of one picture
            still[fr["phase"]] = Image.open(MF.frame_file(d, fr['frame'])).convert("RGB")
        return still[fr["phase"]]

    try:
        for g in groups:
            while follow and not all((d / "frames.json").exists() for d in g):
                time.sleep(0.2)
            loaded = [MF.load(d) for d in g]
            info = loaded[0][0]
            start = n / fps
            stills = [{} for _ in g]
            for rows in zip(*(m for _, m in loaded)):
                halves = [MF.caption(picture(d, fr, st), fr, inf["title"], True)
                          for d, fr, st, (inf, _) in zip(g, rows, stills, loaded)]
                if len(halves) == 1:
                    im = halves[0]
                else:
                    im = Image.new("RGB", (halves[0].width, sum(h.height for h in halves)))
                    for k, h in enumerate(halves):
                        im.paste(h, (0, k * halves[0].height))
                if enc is None:      # frames go straight into ffmpeg as raw pixels: no temporary image files
                    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                                            f"{im.width}x{im.height}", "-framerate", str(fps), "-i", "-", "-c:v", "libx264",
                                            "-pix_fmt", "yuv420p", "-crf", "21", "-preset", "veryfast", "-threads", "2", str(out)],
                                           stdin=subprocess.PIPE)
                enc.stdin.write(im.tobytes())
                n += 1
            lines.append(f"{start:5.1f} s: {MF.about_text(info).split(' A blocky')[0]}"
                         + (" (top: sideways view, bottom: forward view)" if len(g) > 1 else ""))
    finally:
        if enc is not None:
            enc.stdin.close()
            enc.wait()
    info0 = ", ".join(MF.load(g[0])[0]["title"] for g in groups)
    common = MF.about_text(MF.load(dirs[0])[0]).split(" A blocky", 1)[1]
    out.with_suffix(".txt").write_text(
        f"One video of all {len(groups)} variations ({info0}), one after another, at {fps / MF.load(dirs[0])[0].get("fps_sim", 60):g}x speed (real time = 1x). Each clip: a blocky"
        + common + "\n\nWhere each variation starts:\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{out}: {len(groups)} variations, {n} frames, {n / fps:.1f} s")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--follow"]
    main(a[0], a[1], int(a[2]) if len(a) > 2 else 30, follow="--follow" in sys.argv)
