"""Animate a rigged blocky character doing a wraparound variation, from its simulator path (trajectory.py).

    blender -b -t 2 --python practice/references/animate_wrap.py -- <path_NN.json> <frames folder> [every Nth frame]

Renders one PNG per simulator frame (60 per second) plus a short idle before and a hold after the jump.
practice/references/make_flipbook.py turns the frames into an MP4 and a one-picture flipbook.
The rig has a torso, head, two arms swinging from the shoulders and two legs swinging from the hips:
running swings the legs sideways (strafing), the jump raises the arms; limb animation is off by default
(ANIMATE_LIMBS), so the rig keeps a standing pose and just slides along the path.

Shift lock with one key held (D, or A for the other side): the body always faces the camera direction and the held
key moves it sideways, so the facing is the movement direction turned 90 degrees toward the wall. The camera sits
behind the body like the shift-lock camera and turns with it, so the character always moves sideways across the
screen while the view swings round the wall's end, as when the player turns the camera with the mouse.
"""
import json
import math
import os
import shutil
import sys

import bpy
import mathutils

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ARGS = sys.argv[sys.argv.index("--") + 1:]
sys.argv = [sys.argv[0], "--", ARGS[1]]         # render_wraparound reads its own args from here
import render_wraparound as R  # noqa: E402

PATH = json.load(open(ARGS[0], encoding="utf-8"))
OUT = ARGS[1]
STEP = int(ARGS[2]) if len(ARGS) > 2 else 1     # render every Nth frame only (quick checks)
IDLE, HOLD = 10, 18                              # frames before the run and after landing
IMG = os.environ.get("REF_IMG", "BMP").upper()   # BMP saves ~0.01 s a frame over PNG (measured: batch 49 -> 41 s), same pixels
EXT = {"PNG": "png", "BMP": "bmp", "TIFF": "tif", "JPEG": "jpg"}[IMG]
VIDEO_FPS = 30                                   # make_video.py plays the rendered frames at this rate
SIM_STEP = 60 // VIDEO_FPS                       # path frames per rendered frame (paths are 60 per second)


def joint(name, parent, loc):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.parent = parent
    e.location = loc
    return e


def limb(size, color, parent, offset):
    o = R.block(size, (0, 0, 0), color, bevel=0.08)
    o.parent = parent
    o.location = R.bl(*offset)
    return o


def clone(root, name):
    """Copy a rig (its empties and meshes, each mesh with its own data so its materials can change) without bpy.ops."""
    col = bpy.context.scene.collection
    def copy(ob, parent):
        c = ob.copy()
        if ob.data is not None:
            c.data = ob.data.copy()
        col.objects.link(c)
        c.parent = parent
        c.matrix_parent_inverse = ob.matrix_parent_inverse.copy()
        for ch in ob.children:
            copy(ch, c)
        return c
    c = copy(root, None)
    c.name = name
    return c


def ghost_glass(root, alpha=0.4):
    """See-through copies of the ghost rig's materials, so both racers show where they overlap."""
    stack = list(root.children)
    while stack:
        ob = stack.pop()
        stack += list(ob.children)
        if ob.type != "MESH":
            continue
        for slot in ob.material_slots:
            if slot.material is None:
                continue
            m = slot.material.copy()
            m.blend_method = "BLEND"
            if hasattr(m, "shadow_method"):
                m.shadow_method = "HASHED"
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.use_nodes else None
            if bsdf is not None:
                bsdf.inputs["Alpha"].default_value = alpha
            slot.material = m


SHIRTS = {"sideways": (52, 142, 64), "forward": (230, 120, 20)}   # race clips: green = sideways, orange = forward


def rig(shirt=(52, 142, 64), pants=(13, 105, 172), skin=(245, 205, 48), name="root"):
    """Feet at the root's origin; facing +y in Blender (forward +z in Roblox)."""
    root = joint(name, None, (0, 0, 0))
    torso = limb((2, 2, 1), shirt, root, (0, 3, 0))
    head = limb((1.25, 1.25, 1.25), skin, root, (0, 4.65, 0))
    face = R.block((0.5, 0.18, 0.05), (0, 0, 0), (27, 42, 53), bevel=0)   # a mouth so you can see which way it faces
    face.parent = root
    face.location = R.bl(0, 4.45, 0.64)
    joints = {}
    for side, x in (("L", -1.5), ("R", 1.5)):
        sh = joint("shoulder" + side, root, R.bl(x, 3.9, 0))
        limb((1, 2, 1), skin, sh, (0, -1.0, 0))
        joints["arm" + side] = sh
    for side, x in (("L", -0.5), ("R", 0.5)):
        hip = joint("hip" + side, root, R.bl(x, 2.0, 0))
        limb((1, 2, 1), pants, hip, (0, -1.0, 0))
        joints["leg" + side] = hip
    return root, joints



S = -1 if PATH["mirror"] else 1


def build_scene():
    if PATH["night"]:
        R.reset(sky=((10, 12, 30), (40, 30, 70)), sun_elev=30, night=True)
        bpy.context.scene.view_settings.exposure = 0.6
        lamp = bpy.data.lights.new("fill", "POINT")
        lamp.energy, lamp.color = 1500, (0.75, 0.8, 1.0)
        lo = bpy.data.objects.new("fill", lamp)
        lo.location = R.bl(S * -6, 10, -10)
        bpy.context.scene.collection.objects.link(lo)
    else:
        R.reset()
    for p in PATH["parts"]:
        size, pos, color = p["size"], p["position"], tuple(p["color"])
        if p["shape"] == "cylinder":
            R.cylinder(size[0] / 2, size[1], pos, color, p["mat"])
        elif p["shape"] == "truss":
            R.truss((pos[0], pos[1] - size[1] / 2, pos[2]), size[1], color)
        else:
            ob = R.block(size, pos, color, p["mat"], bevel=0.02 if min(size) < 1 else 0.06)
            if p.get("glass"):                     # see-through part (squeeze walls), so the body inside shows
                ghost_glass(type("Holder", (), {"children": [ob]})(), alpha=p["glass"])
    R.lava(y=min(-16, PATH.get("landing_y", 0) - 6), center=PATH.get("lava_center", (S * PATH["w"] / 2, -2)),
           size=PATH.get("lava_size", (26, 30)))
    R.scenery()
    fr = PATH["frames"]
    down = PATH["root_to_feet"]
    R.path([(f[1], f[2] - down + 0.4, f[3]) for f in fr[::6]] + [(fr[-1][1], fr[-1][2] - down + 0.4, fr[-1][3])], color=(255, 214, 0))


ANIMATE_LIMBS = False       # the owner wants the rig to just slide along the path, with no running or jumping poses


def pose(joints, kind, phase, fwd=1.0, side=0.0):
    """fwd / side: how much of the movement is along the body's facing and sideways to it (shift lock strafing).
    Does nothing while ANIMATE_LIMBS is off: arms and legs stay straight down."""
    if not ANIMATE_LIMBS:
        return
    if kind == "run":
        s = math.sin(phase)
        for k, sign in (("legL", 1), ("legR", -1), ("armL", -0.8), ("armR", 0.8)):
            joints[k].rotation_euler = (sign * 0.8 * s * fwd, sign * 0.4 * s * side, 0)
        return
    elif kind == "jump":
        a = {"legL": 0.25, "legR": -0.1, "armL": 2.9, "armR": 2.9}
    elif kind == "fall":
        a = {"legL": 0.15, "legR": -0.25, "armL": 2.6, "armR": 2.6}
    else:
        a = {"legL": 0.0, "legR": 0.0, "armL": 0.0, "armR": 0.0}
    for k, v in a.items():
        joints[k].rotation_euler = (v, 0, 0)


CAM_BACK, CAM_UP, LOOK_AHEAD = 10.0, 13.0, 3.0  # shift-lock camera: behind and above the body, looking past it
if PATH["key"] == "W" and not PATH.get("shift_lock", False):
    # straight jump routes: further back and looking further ahead, so the body never hides the next platform
    CAM_BACK, CAM_UP, LOOK_AHEAD = 19.0, 15.0, 7.0
ROUTE = "lava_size" in PATH                     # hop_run.py jump routes: several platforms in a row
LOOK_MOVE = 0.0
if ROUTE and PATH.get("shift_lock", False):
    # sideways jump routes: pull the shift-lock camera back and aim it ahead along the movement, so the platforms
    # coming up are in view beside the side-on body
    CAM_BACK, CAM_UP, LOOK_AHEAD, LOOK_MOVE = 17.0, 12.0, 0.0, 6.0
POV_SAME = bool(PATH.get("pov"))
if POV_SAME:
    # race views (sideways on top, forward below): both use the very same camera, set from the movement direction
    # (90 degrees to the side of it, as the sideways shift-lock camera), so the two halves match and only the body differs
    CAM_BACK, CAM_UP, LOOK_AHEAD, LOOK_MOVE = 17.0, 12.0, 0.0, 6.0
CAM_YAW = math.radians(PATH.get("cam_yaw", 0.0 if PATH["key"] in ("D", "A") else 40.0))
KEY_TURN = {"D": -math.pi / 2, "A": math.pi / 2}.get(PATH["key"], 0.0)  # D/A: facing = movement turned toward the wall; W: straight


ENGINE = os.environ.get("REF_ENGINE", "eevee")   # "fast": Workbench (solid colours + shadows), ~10x faster


def fast_engine():
    """Switch the built scene to Workbench: every material shows its base colour with studio light and shadows."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_shadows, sh.shadow_intensity = True, 0.45
    sh.show_cavity, sh.cavity_type = True, "WORLD"
    sc.display.light_direction = (0.35, 0.45, 0.82)
    sc.display.render_aa = "8"
    sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
    for m in bpy.data.materials:
        nodes = m.node_tree.nodes if m.use_nodes else []
        col = None
        for n in nodes:
            if n.type == "VALTORGB":
                col = n.color_ramp.elements[-1].color
            elif n.type == "TEX_BRICK":
                col = n.inputs["Color1"].default_value
        if col is None and "Principled BSDF" in nodes:
            col = nodes["Principled BSDF"].inputs["Base Color"].default_value
        if col is not None:
            m.diffuse_color = tuple(col[:3]) + (1.0,)
    w = sc.world
    for n in (w.node_tree.nodes if w and w.use_nodes else []):
        if n.type == "VALTORGB":
            w.color = tuple(n.color_ramp.elements[0].color[:3])


def angle_lerp(a, b, k):
    return a + ((b - a + math.pi) % (2 * math.pi) - math.pi) * k


def main():
    import time as _t
    T0 = _t.time()
    os.makedirs(OUT, exist_ok=True)
    build_scene()
    Tb = _t.time()
    root, joints = rig(shirt=SHIRTS.get(PATH.get("style"), (52, 142, 64)))
    # race clips (hop_run.py): the other style runs the same course at the same time as a second character; the two
    # never touch each other (each was solved alone), and the camera follows the winner (PATH)
    G = PATH.get("ghost")
    if G:
        groot, gjoints = rig(shirt=SHIRTS[G["style"]], name="ghost")
        ghost_glass(groot)
        gfr = G["frames"][::SIM_STEP]
        if gfr[-1] is not G["frames"][-1]:
            gfr.append(G["frames"][-1])
        gturn = {"D": -math.pi / 2, "A": math.pi / 2}.get(G["key"], 0.0)
        gface = math.atan2(gfr[0][4], gfr[0][5]) + gturn
        gphase, glast = 0.0, None
    # onion skin: see-through copies of the character trailing it by 0.1, 0.2, 0.3 and 0.4 s, fading out, so one
    # frame shows how it has been moving
    ONION = [(3, 0.35), (6, 0.25), (9, 0.17), (12, 0.1)] if PATH.get("onion") else []
    onion = []
    for k, (lag, alpha) in enumerate(ONION):
        o_root = clone(root, f"onion{k}")      # a copy of the main rig: much faster than building it again
        ghost_glass(o_root, alpha)
        onion.append((lag, o_root))
    hist = []
    Tr = _t.time()
    # the path holds 60 frames per simulated second; the video plays 30 per second, so render every other one:
    # real time (WalkSpeed 16 shows as 16 studs per second) and half the frames to render
    fr = PATH["frames"][::SIM_STEP]
    if fr[-1] is not PATH["frames"][-1]:
        fr.append(PATH["frames"][-1])
    down = PATH["root_to_feet"]
    n_move = max(len(fr), len(gfr)) if G else len(fr)
    keys = ([("idle", fr[0])] * IDLE) + [("move", f) for f in fr] + ([("land", fr[-1])] * (n_move - len(fr) + HOLD))
    face = math.atan2(fr[0][4], fr[0][5]) + KEY_TURN      # heading the body (and camera) points, Roblox x/z
    phase, last, fwd, side = 0.0, None, 1.0, 0.0
    sc = bpy.context.scene
    sc.eevee.taa_render_samples = int(os.environ.get("REF_SAMPLES", "24"))   # 6-8 is plenty for quick previews
    if ENGINE == "fast":
        fast_engine()
    im = sc.render.image_settings              # saving was most of each frame's time: store frames uncompressed
    im.file_format, im.color_mode, im.color_depth, im.compression = "PNG", "RGB", "8", 0
    if IMG != "PNG":                       # REF_IMG=BMP: frames as BMP (no PNG encoding when saving)
        im.file_format = IMG
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    # Fast look (default, measured on one 91-frame clip: 17.6 s -> 8.2 s, and it looks the same or better):
    # Standard colour instead of AgX (AgX's colour transform runs on the CPU for every saved frame and cost ~5.5 s),
    # no bloom (-3 s), no ambient occlusion (-2 s), hard shadows with smaller shadow maps. REF_LOOK=full restores
    # the old settings.
    if os.environ.get("REF_LOOK", "fast") != "full":
        sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
        sc.eevee.use_soft_shadows, sc.eevee.use_gtao, sc.eevee.use_bloom = False, False, False
        sc.eevee.shadow_cube_size, sc.eevee.shadow_cascade_size = "512", "1024"
        sc.render.dither_intensity = 0     # dither noise cost ~0.02 s a frame on the CPU; invisible (mean 0.3/255)
    if os.environ.get("REF_EXEC"):            # speed experiments: extra scene settings as Python (make_batch benches)
        exec(os.environ["REF_EXEC"], {"sc": sc, "bpy": bpy})
    R.camera((0, 20, -20), (0, 0, 0), lens=30)
    cam = sc.camera
    eye = look = None
    log = []
    Tk = _t.time()
    for i, (what, f) in enumerate(keys):
        t, x, y, z, mx, mz, jump, state = f
        if what == "move":
            if last is not None:
                phase += math.hypot(x - last[1], z - last[3]) * 1.1
            # exact_facing paths (sideways_path.py) turn smoothly already, so the body is locked at exactly 90 degrees
            # to the movement; older paths steer in steps, so the turn is smoothed like a mouse turning the camera
            if mx or mz:                       # no key held (W let go mid-air): keep the last facing
                face = angle_lerp(face, math.atan2(mx, mz) + KEY_TURN, 1.0 if PATH.get("exact_facing") else 0.35)
            fx, fz = math.sin(face), math.cos(face)
            fwd, side = abs(mx * fx + mz * fz), abs(mx * fz - mz * fx)
            kind = "run" if state == "Running" else "jump" if state == "Jumping" else "fall"
            last = f
        else:
            kind = "idle"
        feet = y - down
        if what == "land":                      # settle onto the landing's top surface
            feet = max(p["position"][1] + p["size"][1] / 2 for p in PATH["parts"] if p["kind"] == "goal")
        root.location = R.bl(x, feet, z)
        root.rotation_euler = (0, 0, -face)
        hist.append((tuple(root.location), tuple(root.rotation_euler)))
        for lag, o_root in onion:
            j = i - lag if i - lag >= IDLE else min(i, IDLE)
            o_root.location, o_root.rotation_euler = hist[min(j, len(hist) - 1)]
            o_root.keyframe_insert("location", frame=i)
            o_root.keyframe_insert("rotation_euler", frame=i)
        # Shift-lock camera: directly behind the body and turning with it, so the strafing character always crosses
        # the screen sideways; position is smoothed like Roblox's camera.
        fx, fz = math.sin(face), math.cos(face)
        # straight runs (W, no shift lock) swing the camera CAM_YAW to the side, so the gap and the obstacle ahead are
        # not hidden behind the body; shift-lock runs keep it straight behind
        cface = (face - KEY_TURN - math.pi / 2) if POV_SAME else face + CAM_YAW
        cfx, cfz = math.sin(cface), math.cos(cface)
        want_eye = mathutils.Vector((x - cfx * CAM_BACK, feet + CAM_UP, z - cfz * CAM_BACK))
        mvx, mvz = math.sin(face - KEY_TURN), math.cos(face - KEY_TURN)   # movement direction
        want_look = mathutils.Vector((x + fx * LOOK_AHEAD + mvx * LOOK_MOVE, feet, z + fz * LOOK_AHEAD + mvz * LOOK_MOVE))
        if POV_SAME:
            want_look = mathutils.Vector((x + mvx * LOOK_MOVE, feet, z + mvz * LOOK_MOVE))
        if what != "land" or eye is None:          # the camera holds still after landing (those frames are copies)
            # smoothing per rendered frame, the same per second as 0.18 / 0.25 per 60 Hz frame
            eye = want_eye if eye is None else eye.lerp(want_eye, 1 - (1 - 0.18) ** SIM_STEP)
            look = want_look if look is None else look.lerp(want_look, 1 - (1 - 0.25) ** SIM_STEP)
        cam.location = R.bl(*eye)
        cam.rotation_euler = (mathutils.Vector(R.bl(*look)) - mathutils.Vector(R.bl(*eye))).to_track_quat("-Z", "Y").to_euler()
        pose(joints, kind, phase, *((fwd, side) if what == "move" else (1.0, 0.0)))
        if G:
            gi = min(max(i - IDLE, 0), len(gfr) - 1)
            gf = gfr[gi]
            _, gx, gy, gz, gmx, gmz, _, gstate = gf
            gmoving = IDLE <= i < IDLE + len(gfr)
            if gmoving:
                if glast is not None:
                    gphase += math.hypot(gx - glast[1], gz - glast[3]) * 1.1
                glast = gf
                if gmx or gmz:
                    gface = math.atan2(gmx, gmz) + gturn
            gfx, gfz = math.sin(gface), math.cos(gface)
            gkind = ("run" if gstate == "Running" else "jump" if gstate == "Jumping" else "fall") if gmoving else "idle"
            groot.location = R.bl(gx, gy - down, gz)
            groot.rotation_euler = (0, 0, -gface)
            pose(gjoints, gkind, gphase, *((abs(gmx * gfx + gmz * gfz), abs(gmx * gfz - gmz * gfx)) if gmoving else (1.0, 0.0)))
            for ob in (groot,):          # like the main rig, the ghost slides (no limb animation)
                ob.keyframe_insert("location", frame=i)
                ob.keyframe_insert("rotation_euler", frame=i)
        # key every frame, then render the whole clip in one call (far less per-frame overhead than one call each)
        for ob in (root, cam):
            ob.keyframe_insert("location", frame=i)
            ob.keyframe_insert("rotation_euler", frame=i)
        log.append({"frame": i, "t": t if what == "move" else (0.0 if what == "idle" else t), "phase": what,
                    "state": state if what == "move" else ("Idle" if what == "idle" else "Landed"), "jump_pressed": bool(jump) and what == "move",
                    "move": [mx, mz] if what == "move" else [0, 0], "root": [x, y, z],
                    "facing_deg": round(math.degrees(face), 1)})
    for ob in (root, cam, *((groot,) if G else ()), *(o for _, o in onion)):
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
    # the idle frames are all the same picture, and so are the landing-hold frames: render one of each and copy it
    first, last = IDLE - 1, IDLE + n_move
    sc.frame_start, sc.frame_end, sc.frame_step = first, last, STEP
    sc.render.filepath = os.path.join(OUT, "frame_###")
    T1 = _t.time()
    bpy.ops.render.render(animation=True)
    T2 = _t.time()
    if STEP == 1:
        for i in list(range(0, first)) + list(range(last + 1, len(keys))):
            src, dst = os.path.join(OUT, f"frame_{first if i < first else last:03d}.{EXT}"), os.path.join(OUT, f"frame_{i:03d}.{EXT}")
            try:                                 # a hard link: the same picture with no copy written to disk
                os.link(src, dst)
            except OSError:
                shutil.copyfile(src, dst)
    with open(os.path.join(OUT, "frames.json"), "w", encoding="utf-8") as fh:
        json.dump({"fps_sim": VIDEO_FPS, "title": PATH["title"], "what": PATH["what"], "mirror": PATH["mirror"], "key": PATH["key"],
                   "shift_lock": PATH.get("shift_lock", True), "about": PATH.get("about"),
                   "style": PATH.get("style"), "race": PATH.get("race"),
                   "physics_used": PATH["physics_used"], "controller": PATH["controller"],
                   "success_rate_with_small_errors": PATH["success_rate_with_small_errors"], "frames": log}, fh)
    print(f"TIMING setup {T1 - T0:.2f} s (scene {Tb - T0:.2f}, rigs {Tr - Tb:.2f}, keys {T1 - Tk:.2f}), render {T2 - T1:.2f} s ({last - first + 1} frames), finish {_t.time() - T2:.2f} s", flush=True)


main()
