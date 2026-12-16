"""Turn the animate_wrap.py frames into an MP4 and a one-picture flipbook, with a caption on every frame.

    python -I practice/references/make_flipbook.py <frames folder> <out name, no extension>
    python -I practice/references/make_flipbook.py all <folder of vNN frame folders> <out folder>

Writes <out>.mp4 (the run at real speed, then again at quarter speed) and <out>_flipbook.jpg (12 key
frames in a 4 x 3 grid, read left to right, top to bottom), each with a .txt description beside it.
Every frame's caption shows the time since the run started, the character state and the held inputs.
"all" does that for every variant (wrap_NN.*) and also writes wrap_all.mp4 (all variants playing at once
in a 5 x 4 grid) and wrap_all_flipbook.jpg (every variant as one row of 6 frames, in one picture).
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont



def frame_file(folder, i):
    """A rendered frame of animate_wrap.py: frame_NNN.png, or .bmp/.tif/.jpg when it rendered another format."""
    for ext in ("png", "bmp", "tif", "jpg"):
        f = folder / f"frame_{i:03d}.{ext}"
        if f.exists():
            return f
    return folder / f"frame_{i:03d}.png"

def font(size):
    for f in ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


KEYS = [("Q", 0, 0, 1), ("W", 1, 0, 1), ("E", 2, 0, 1), ("L", 3.4, 0, 1), ("R", 4.4, 0, 1),
        ("A", 0, 1, 1), ("S", 1, 1, 1), ("D", 2, 1, 1), ("Shift", 0, 2, 1.5), ("Space", 1.6, 2, 2.4)]


def hud(im, fr, big):
    """Keyboard overlay in the bottom-left corner: held keys light up purple; Shift is lit while shift lock is on."""
    d = ImageDraw.Draw(im)
    k = 34 if big else 22
    f = font(15 if big else 10)
    x0, y0 = 14, im.height - 3 * k - 22
    d.rounded_rectangle((x0 - 8, y0 - 8, x0 + 5.6 * k, y0 + 3 * k + 4), radius=8, fill=(30, 30, 38))
    on = set(fr["held"].replace(" ", "").split("+")) | ({"Shift"} if fr.get("shift", True) else set())
    for name, cx, cy, w in KEYS:
        x, y = x0 + cx * k, y0 + cy * k
        lit = name in on
        d.rounded_rectangle((x, y, x + w * k - 5, y + k - 5), radius=5, fill=(150, 80, 230) if lit else (52, 52, 62),
                            outline=(200, 200, 210) if lit else (90, 90, 100))
        tw = d.textlength(name, font=f)
        d.text((x + (w * k - 5 - tw) / 2, y + (k - 5) / 2 - (8 if big else 6)), name, font=f, fill=(255, 255, 255))


def caption(img, fr, title, big):
    im = img.convert("RGB")
    d = ImageDraw.Draw(im)
    h = 46 if big else 30
    d.rectangle((0, 0, im.width, h), fill=(88, 44, 140))
    f = font(26 if big else 17)
    state = {"Running": "running", "Jumping": "jumping (rising)", "Freefall": "falling", "Idle": "standing at the start", "Climbing": "climbing",
             "SteppingUp": "stepping up", "Landed": "landed"}[fr["state"]]
    txt = f"{title}   t = {fr['t']:.2f} s   {state}   held: {fr['held']}"
    d.text((12, 8 if big else 5), txt, font=f, fill=(255, 255, 255))
    hud(im, fr, big)
    return im


def load(src):
    info = json.loads((pathlib.Path(src) / "frames.json").read_text(encoding="utf-8"))
    meta = info["frames"]
    key = info.get("key", "W")
    t_jump = None
    for fr in meta:
        fr["shift"] = info.get("shift_lock", True)
    for fr in meta:                              # Space is tapped as the jump starts (shown for 0.1 s)
        moving = fr["phase"] == "move" and any(fr.get("move", [1, 1]))   # move [0, 0]: the key was let go mid-air
        fr["held"] = key if moving else "none"
        if fr["phase"] == "move" and fr["state"] == "Jumping":
            t_jump = fr["t"] if t_jump is None else t_jump      # every jump of a route shows its own Space tap
            if fr["t"] - t_jump < 0.1:
                fr["held"] = f"{key} + Space" if moving else "Space"
        else:
            t_jump = None
    return info, meta


def about_text(info):
    if info.get("about"):
        return f"{info['title']}. {info['what']} {info['about']}"
    ph = info["physics_used"]
    side = "left" if info["mirror"] else "right"
    return (f"{info['title']}. {info['what']} A blocky R15-sized character runs along the wall, jumps out past its end and "
            f"curves around it ({side}-hand wrap) onto the landing behind it. The movement is the simulator's solved run "
            f"(practice/sim.py: WalkSpeed {ph['walk_speed']:g}, gravity {ph['gravity']:g}, default jump height), rendered in "
            f"Blender, not a game recording. Shift lock is on and the only movement key held is {info['key']} (Space taps "
            f"the jump): the body faces the wall, so {info['key']} slides the character sideways along it, and past the "
            "wall's end the player turns the camera toward the wall, which turns the body and swings the sideways "
            "movement round the end onto the landing. The camera stays behind the body as in shift lock, so the "
            "character always crosses the screen sideways while the view turns. The dotted line is the whole route. The purple bar on each frame shows "
            "time since the run started, the character state and the held inputs; the key overlay in the corner lights "
            "up held keys (Shift stays lit because shift lock is on).")


def main(src, out):
    src, out = pathlib.Path(src), pathlib.Path(out)
    info, meta = load(src)
    title = info["title"]
    tmp = pathlib.Path(tempfile.mkdtemp())
    try:
        n = 0
        for speed, reps in (("real speed", 1), ("1/4 speed", 4)):
            for fr in meta:
                im = caption(Image.open(frame_file(src, fr['frame'])), fr, f"{title} ({speed})", True)
                for _ in range(reps):
                    im.save(tmp / f"v{n:05d}.png")
                    n += 1
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "60", "-i", str(tmp / "v%05d.png"), "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "slow", "-threads", "2", str(out) + ".mp4"], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    move = [fr for fr in meta if fr["phase"] == "move"]
    pick = [move[round(i * (len(move) - 1) / 10)] for i in range(11)] + [meta[-1]]
    tw, th, cols = 640, 360, 4
    sheet = Image.new("RGB", (cols * tw, 3 * th), (24, 22, 30))
    lines = []
    for i, fr in enumerate(pick):
        im = Image.open(frame_file(src, fr['frame'])).resize((tw, th), Image.LANCZOS)
        sheet.paste(caption(im, fr, f"{i + 1}", False), ((i % cols) * tw, (i // cols) * th))
        lines.append(f"Frame {i + 1}: t = {fr['t']:.2f} s, state {fr['state']}, held {fr['held']}, "
                     f"root at x {fr['root'][0]:.1f}, y {fr['root'][1]:.1f}, z {fr['root'][2]:.1f} studs.")
    sheet.save(str(out) + "_flipbook.jpg", quality=92, optimize=True)
    about = about_text(info)
    pathlib.Path(str(out) + ".txt").write_text(about + " The video plays the run at real speed, then again at quarter speed.\n",
                                               encoding="utf-8", newline="\n")
    pathlib.Path(str(out) + "_flipbook.txt").write_text(
        "Flipbook: 12 frames of the animation in one picture, 4 per row, read left to right, top to bottom. " + about
        + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{out}.mp4 and {out}_flipbook.jpg written")


def main_all(root, out):
    root, out = pathlib.Path(root), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    dirs = sorted(p for p in root.iterdir() if p.is_dir() and (p / "frames.json").exists())
    for d in dirs:
        main(d, out / f"wrap_{d.name[1:]}")

    # all variants playing at once, 5 x 4, each tile padded with its last frame to the longest video
    vids = [out / f"wrap_{d.name[1:]}.mp4" for d in dirs]
    cols, tw, th = 5, 384, 216
    ins, filt = [], []
    for i, v in enumerate(vids):
        ins += ["-i", str(v)]
        filt.append(f"[{i}:v]scale={tw}:{th},tpad=stop_mode=clone:stop_duration=20[v{i}]")
    lay = "|".join(f"{(i % cols) * tw}_{(i // cols) * th}" for i in range(len(vids)))
    filt.append("".join(f"[v{i}]" for i in range(len(vids))) + f"xstack=inputs={len(vids)}:layout={lay}:fill=black,"
                "trim=duration=" + str(max(float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                                                  "csv=p=0", str(v)], capture_output=True, text=True).stdout) for v in vids)) + "[o]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(filt), "-map", "[o]", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "medium", "-threads", "2", str(out / "wrap_all.mp4")], check=True)

    # every variant as one row of 6 frames, all in one picture
    per, fw, fh, lab = 6, 320, 180, 28
    sheet = Image.new("RGB", (per * fw, len(dirs) * (fh + lab)), (24, 22, 30))
    d2 = ImageDraw.Draw(sheet)
    f = font(18)
    lines = []
    for r, d in enumerate(dirs):
        info, meta = load(d)
        move = [fr for fr in meta if fr["phase"] == "move"]
        pick = [move[round(i * (len(move) - 1) / (per - 2))] for i in range(per - 1)] + [meta[-1]]
        y = r * (fh + lab)
        d2.rectangle((0, y, sheet.width, y + lab - 1), fill=(88, 44, 140))
        d2.text((10, y + 4), info["title"].replace("Wraparound ", "#") + "   (left to right: run, jump, around the end, land)", font=f, fill=(255, 255, 255))
        for c, fr in enumerate(pick):
            im = Image.open(frame_file(d, fr['frame'])).convert("RGB").resize((fw, fh), Image.LANCZOS)
            ImageDraw.Draw(im).text((6, fh - 22), f"{fr['t']:.2f} s {fr['held']}", font=font(14), fill=(255, 255, 255))
            sheet.paste(im, (c * fw, y + lab))
        lines.append(f"Row {r + 1}: {about_text(info).split(' A blocky')[0]}")
    sheet.save(out / "wrap_all_flipbook.jpg", quality=88, optimize=True)
    common = about_text(load(dirs[0])[0]).split(" A blocky", 1)[1]
    (out / "wrap_all_flipbook.txt").write_text(
        f"Flipbook of all {len(dirs)} wraparound variations in one picture: one row per variation, 6 frames per row read left "
        "to right (running along the wall, the jump, going round the wall's end, landing); each frame's corner shows the time "
        "and held keys. In every row: a blocky" + common + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (out / "wrap_all.txt").write_text(
        f"All {len(dirs)} wraparound variations playing at the same time in a 5 x 4 grid (row by row: variation 1 top left to "
        f"{len(dirs)} bottom right); each tile is that variation's own video (real speed, then quarter speed) and holds its last "
        "frame until the longest one ends.\n\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(dirs)} variants, wrap_all.mp4 and wrap_all_flipbook.jpg written")


if __name__ == "__main__":
    if sys.argv[1] == "all":
        main_all(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1], sys.argv[2])
