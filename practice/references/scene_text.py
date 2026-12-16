"""Write a reference video's scene as a text file: every part, and the body's collision box on every frame.

    python -I practice/references/scene_text.py <video.mp4> <out.scene.txt> <clip> [<clip> ...]
    python -I practice/references/scene_text.py --check <file.scene.txt>     parse it back and print a summary

A <clip> is one rendered clip of the video, in the order it plays: "path.json=frames_folder" (the stage the solver
wrote, and the animate_wrap.py folder whose frames.json holds what was rendered). A race clip (two characters on one
course, stacked views) is "pathA.json=framesA,pathB.json=framesB" (sideways first, forward second).

The file is plain text in [sections] made of "key = value" lines and whitespace-separated tables with a "#" header
line naming the columns, so it can be read by a person, another AI agent, or parse() below, and rebuilt into the
path JSON that animate_wrap.py renders (to_path()). The format is described at the top of every file it writes.
"""
import bisect
import json
import math
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import sim  # noqa: E402

RATE = 30                    # track rows per second of run time
TORSO_TOP = 1.0              # torso top above the root (R15: top of the HumanoidRootPart, about the UpperTorso top)
BODY_W, BODY_D = 2.0, 1.0    # R15 torso + legs merged: 2 studs wide (shoulder to shoulder), 1 stud deep

HEADER = f"""# OBBY SCENE TEXT v1
# A Roblox obby reference video, written so it can be rebuilt and re-rendered, or read by an AI agent to learn the
# move. Units are studs and seconds; axes are Roblox world axes (Y up). One [video] section, then per clip one
# [clip N], [parts N] and [track N] section, in the order the clips play in the video.
#
# [parts N]  one line per part. Every part is an axis-aligned box (no rotation: orientation rx ry rz = 0 0 0, degrees)
#   given by its centre and full size. shape "truss" is a climbable TrussPart column of that box size. kind:
#   safe = stand on it, goal = the platform the run ends on, wall = solid obstacle (touching its side is a fail in the
#   solver), ceiling = solid slab overhead, kill = lava (touching it kills). transparency 0 = solid, 1 = invisible.
#   route = order of the platforms the run takes (- = not a route platform).
#
# [track N]  the character's collision on every 1/{RATE} s of the run (rows at {RATE} FPS of real run time, t = 0 when
#   the run starts). Each body is one merged torso+legs box, {BODY_W:g} wide x {BODY_D:g} deep, from the feet
#   ({sim.BODY_DOWN:g} studs below the root, the HumanoidRootPart centre) up to the torso top ({TORSO_TOP:g} above the
#   root): {sim.BODY_DOWN + TORSO_TOP:g} tall. Columns:
#     frame      row number (0 = run start)
#     t          run time, seconds
#     video_s    when this moment shows in the video, seconds from the start of the video file
#     body       which character (sideways / forward in race clips, else "player")
#     cx cy cz   centre of the box
#     sx sy sz   size of the box in its own axes: width (right), height (up), depth (look)
#     yaw        turn about Y in degrees; the box's look (front) direction is (lx, 0, lz) = (sin yaw, 0, cos yaw)
#     lx lz      look direction (the face of the box), unit vector on the ground
#     state      Humanoid state: Idle, Running, Jumping, Freefall, Climbing, SteppingUp (landed with the feet below the top), Landed
#     keys       keys held this frame, joined by + (W A S D Space Shift); "-" = none. Shift = shift lock on.
#     move_x move_z   world direction the held movement key pushes (0 0 = no key, coasting)
#   The root (HumanoidRootPart centre) is (cx, cy + {(sim.BODY_DOWN - TORSO_TOP) / 2:g}, cz); the feet are at cy - {(sim.BODY_DOWN + TORSO_TOP) / 2:g}.
"""


def _probe(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries",
                          "stream=nb_read_frames,r_frame_rate,width,height", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return int(s["nb_read_frames"]), float(num) / float(den), s["width"], s["height"]


def _angle_lerp(a, b, f):
    d = (b - a + 180) % 360 - 180
    return a + d * f


def _samples(rows, ok=True):
    """Resample a clip's rendered rows (frames.json) to RATE per second of run time. Returns a list of dicts."""
    move = [r for r in rows if r["phase"] == "move"]
    land = [r for r in rows if r["phase"] == "land"]
    ts = [r["t"] for r in move]
    out, k, prev_t = [], 0, -1.0
    end = ts[-1]
    n = int(math.floor(end * RATE + 1e-6)) + 1
    for i in range(n + 1):
        t = round(min(i / RATE, end), 4) if i < n else None
        if t is None:                                    # one last row: landed and standing still
            if not land or not ok:                       # a failed run (stuck or fallen) ends where it is
                break
            r = land[0]
            out.append({"t": round(end + 1 / RATE, 4), "root": r["root"], "yaw": r["facing_deg"], "state": "Landed",
                        "move": [0, 0], "jump": False, "row": r["frame"]})
            break
        j = bisect.bisect_right(ts, t + 1e-9) - 1
        a = move[max(j, 0)]
        b = move[min(j + 1, len(move) - 1)]
        f = 0.0 if b["t"] == a["t"] else (t - a["t"]) / (b["t"] - a["t"])
        root = [a["root"][q] + (b["root"][q] - a["root"][q]) * f for q in range(3)]
        jumped = any(r["jump_pressed"] for r in move if prev_t < r["t"] <= t + 1e-9) or (i == 0 and a["jump_pressed"])
        out.append({"t": t, "root": root, "yaw": _angle_lerp(a["facing_deg"], b["facing_deg"], f), "state": a["state"],
                    "move": a["move"], "jump": jumped, "row": a["frame"] if f < 0.5 else b["frame"]})
        prev_t = t
    return out


def _keys(path, s):
    keys = []
    if s["move"][0] or s["move"][1]:
        keys.append(path.get("key", "W"))
    if s["jump"]:
        keys.append("Space")
    if path.get("shift_lock", path.get("key") in ("D", "A")):
        keys.append("Shift")
    return "+".join(keys) or "-"


def _f(v):
    return f"{v:.3f}".rstrip("0").rstrip(".") if abs(v) > 5e-4 else "0"


def write(video, out, clips):
    """clips: list of [(path_json, frames_dir), ...] (one pair, or two for a race clip)."""
    video, out = pathlib.Path(video), pathlib.Path(out)
    n_frames, fps, w, h = _probe(video)
    loaded = []
    for clip in clips:
        loaded.append([(json.loads(pathlib.Path(p).read_text(encoding="utf-8")),
                        json.loads((pathlib.Path(f) / "frames.json").read_text(encoding="utf-8"))) for p, f in clip])
    rendered = sum(len(c[0][1]["frames"]) for c in loaded)
    # the video either plays every rendered frame once, or once and then again at quarter speed (older clips)
    replay = 4 if n_frames == rendered * 5 else 0
    lines = [HEADER, "[video]", f"file = {video.name}", f"fps = {fps:g}", f"frames = {n_frames}",
             f"duration_s = {n_frames / fps:.3f}", f"size = {w}x{h}", f"clips = {len(loaded)}",
             f"track_rate = {RATE}",
             "replay = " + ("the whole video plays once at the speed below, then again at quarter of that speed "
                            f"(video frames {rendered}..{n_frames - 1}, each rendered frame shown 4 times)" if replay
                            else "none"),
             "body_box = merged torso+legs, "
             f"{BODY_W:g} wide x {BODY_D:g} deep x {sim.BODY_DOWN + TORSO_TOP:g} tall (feet to torso top)",
             f"physics = WalkSpeed {sim.WALK:g}, gravity {sim.GRAVITY:g}, jump rise {sim.RISE:g} (practice/sim.py)", ""]
    start = 0
    for ci, pairs in enumerate(loaded, 1):
        path, fr = pairs[0]
        rows = fr["frames"]
        move = [r for r in rows if r["phase"] == "move"]
        speed = (move[-1]["t"] - move[0]["t"]) / ((move[-1]["frame"] - move[0]["frame"]) / fps) if len(move) > 1 else 1.0
        title = path["title"].split(": ", 1)[1] if path.get("race") else path["title"]
        lines += [f"[clip {ci}]", f"title = {title}", f"what = {path.get('what', '')}",
                  f"template = {path.get('template', 'wraparound')}",
                  "sliders = " + json.dumps(path.get("sliders", {}), separators=(",", ":")),
                  f"video_start_s = {start / fps:.3f}", f"video_frames = {start}..{start + len(rows) - 1}",
                  f"playback_speed = {speed:.2f}x real time",
                  f"idle_frames_before_run = {sum(r['phase'] == 'idle' for r in rows)}",
                  f"hold_frames_after_landing = {sum(r['phase'] == 'land' for r in rows)}"]
        if len(pairs) > 1:
            race = path.get("race", {})
            lines += ["bodies = sideways (shift lock, D held, top half of the video) and forward (W held, bottom half); "
                      "the same course, run at the same time, never touching each other",
                      "result = " + ", ".join(f"{k} {'%.2f s' % v['time'] if v['ok'] else 'fails'}" for k, v in race.items())
                      + f"; winner {path.get('winner')}"]
        else:
            lines += [f"bodies = player (key {path.get('key', 'W')}, shift lock "
                      f"{'on' if path.get('shift_lock', path.get('key') in ('D', 'A')) else 'off'})"]
        lines += [f"controller = {json.dumps(path.get('controller', {}), separators=(',', ':'))}", ""]
        # parts, plus the lava floor the renderer draws under everything
        lines += [f"[parts {ci}]",
                  "# name kind shape cx cy cz sx sy sz rx ry rz r g b material transparency route"]
        for p in path["parts"]:
            (cx, cy, cz), (sx, sy, sz) = p["position"], p["size"]
            lines.append(" ".join([p.get("name") or p["kind"], p["kind"], p.get("shape", "box"),
                                   *map(_f, (cx, cy, cz, sx, sy, sz)), "0", "0", "0",
                                   *map(str, p["color"]), p.get("mat", "plastic"), _f(p.get("glass", 0) and 1 - p["glass"]),
                                   str(p["route"]) if p.get("route") is not None else "-"]))
        lcx, lcz = path.get("lava_center", (path.get("w", 1) * (-1 if path.get("mirror") else 1) / 2, -2))
        lsx, lsz = path.get("lava_size", (26, 30))
        ly = min(-16, path.get("landing_y", 0) - 6)
        lines += [" ".join(["lava", "kill", "box", *map(_f, (lcx, ly - 0.5, lcz, lsx, 1, lsz)), "0", "0", "0",
                            "255", "85", "40", "neon", "0", "-"]), ""]
        # track: one row per body per 1/RATE s of run time
        lines += [f"[track {ci}]", "# frame t video_s body cx cy cz sx sy sz yaw lx lz state keys move_x move_z"]
        samples = [(p.get("style", "player") if len(pairs) > 1 else "player", p, _samples(f["frames"], p.get("race", {}).get(p.get("style"), {}).get("ok", True)))
                   for p, f in pairs]
        mid = (sim.BODY_DOWN - TORSO_TOP) / 2
        for i in range(max(len(s) for _, _, s in samples)):
            for body, p, ss in samples:
                s = ss[min(i, len(ss) - 1)]
                if i >= len(ss):                         # this body's run is over: it stays put while the other runs
                    s = {**s, "t": round(s["t"] + (i - len(ss) + 1) / RATE, 4)}
                x, y, z = s["root"]
                yaw = s["yaw"]
                lx, lz = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
                lines.append(" ".join([str(i), _f(s["t"]), f"{(start + s['row']) / fps:.3f}", body,
                                       _f(x), _f(y - mid), _f(z), _f(BODY_W), _f(sim.BODY_DOWN + TORSO_TOP), _f(BODY_D),
                                       _f(yaw), _f(lx), _f(lz), s["state"], _keys(p, s), _f(s["move"][0]), _f(s["move"][1])]))
        lines.append("")
        start += len(rows)
    if start != (n_frames if not replay else rendered):
        raise SystemExit(f"{video.name}: the clips have {start} rendered frames but the video has {n_frames}")
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def parse(text):
    """Scene text -> {"video": {...}, "clips": [{"info": {...}, "parts": [...], "track": [...]}]}."""
    data, sec, cols = {"video": {}, "clips": []}, None, None
    for line in text.splitlines():
        if not line.strip() or (line.startswith("#") and sec is None):
            continue
        if line.startswith("["):
            name, _, num = line.strip("[]").partition(" ")
            sec, cols = (name, int(num) if num else 0), None
            if name == "clip":
                data["clips"].append({"info": {}, "parts": [], "track": []})
            continue
        if line.startswith("#"):
            cols = line[1:].split()
            continue
        name, num = sec
        if name in ("video", "clip"):
            k, _, v = line.partition(" = ")
            (data["video"] if name == "video" else data["clips"][num - 1]["info"])[k.strip()] = v
        else:
            row = {}
            for c, v in zip(cols, line.split()):
                try:
                    row[c] = float(v) if c not in ("name", "frame", "route") else (int(v) if c == "frame" else v)
                except ValueError:
                    row[c] = v
            data["clips"][num - 1][name].append(row)
    return data


def to_path(clip, body=None):
    """One parsed clip -> a path dict animate_wrap.py can render again (parts + 30 Hz frames of one body)."""
    parts = []
    for p in clip["parts"]:
        if p["kind"] == "kill":
            continue
        q = {"size": [p["sx"], p["sy"], p["sz"]], "position": [p["cx"], p["cy"], p["cz"]], "kind": p["kind"],
             "shape": p["shape"], "color": [int(p["r"]), int(p["g"]), int(p["b"])], "mat": p["material"],
             "name": p["name"]}
        if p["route"] != "-":
            q["route"] = int(p["route"])
        if p["transparency"]:
            q["glass"] = 1 - p["transparency"]
        parts.append(q)
    rows = [r for r in clip["track"] if body is None or r["body"] == body]
    body = body or rows[0]["body"]
    mid = (sim.BODY_DOWN - TORSO_TOP) / 2
    frames = [[r["t"], r["cx"], round(r["cy"] + mid, 3), r["cz"], r["move_x"], r["move_z"],
               int("Space" in r["keys"]), r["state"]] for r in rows if r["state"] != "Landed"]
    keys = rows[0]["keys"]
    info = clip["info"]
    return {"title": info["title"], "what": info["what"], "parts": parts, "frames": frames,
            "frame_keys": ["t", "x", "y", "z", "move_x", "move_z", "jump", "state"],
            "key": "D" if body == "sideways" or "D" in keys.split("+") else "W", "shift_lock": "Shift" in keys,
            "root_to_feet": sim.BODY_DOWN, "exact_facing": True, "mirror": False, "night": False, "w": 2}


def check(path):
    data = parse(pathlib.Path(path).read_text(encoding="utf-8"))
    v = data["video"]
    print(f"{v['file']}: {v['frames']} frames at {v['fps']} fps, {len(data['clips'])} clips")
    for c in data["clips"]:
        bodies = sorted({r["body"] for r in c["track"]})
        p = to_path(c, bodies[0])
        print(f"  {c['info']['title']}: {len(c['parts'])} parts, {len(c['track'])} track rows ({', '.join(bodies)}), "
              f"rebuilt path {len(p['parts'])} parts / {len(p['frames'])} frames")
    return data


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--check":
        check(a[1])
    else:
        clips = [[tuple(pair.split("=")) for pair in c.split(",")] for c in a[2:]]
        print(write(a[0], a[1], clips))
