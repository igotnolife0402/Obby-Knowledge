"""Render 20 reference pictures of the wraparound obstacle in Blender (Eevee), Roblox style.

    blender -b -t 2 --python practice/references/render_wraparound.py -- <out folder> [variant numbers]

Each variant is built from plain blocks with Roblox sizes (1 Blender unit = 1 stud) and rendered with
a .txt description beside it. Roblox axes are used in the variant list (x sideways, y up, z forward)
and converted to Blender's (x, z, y). The character is a 5-stud blocky R15-sized figure for scale.
"""
import math
import os
import sys

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["."]
OUT = ARGS[0]
ONLY = {int(a) for a in ARGS[1:]}          # optional: render only these variant numbers
W, H = 1280, 720

# ---------------------------------------------------------------- materials

def srgb(c):
    return tuple(((v / 255) / 12.92 if v / 255 <= 0.04045 else (((v / 255) + 0.055) / 1.055) ** 2.4) for v in c) + (1.0,)


_mats = {}


def mat(color, kind="plastic"):
    key = (color, kind)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(f"{kind}_{color}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = srgb(color)
    bsdf.inputs["Roughness"].default_value = 0.45
    if kind == "neon":
        bsdf.inputs["Emission Color"].default_value = srgb(color)
        bsdf.inputs["Emission Strength"].default_value = 2.0
    elif kind == "lava":
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.08
        noise.inputs["Detail"].default_value = 4
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = srgb((120, 20, 0))
        ramp.color_ramp.elements[1].color = srgb(color)
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.6
    elif kind == "brick":
        tex = nt.nodes.new("ShaderNodeTexBrick")
        tex.inputs["Color1"].default_value = srgb(color)
        tex.inputs["Color2"].default_value = srgb(tuple(int(v * 0.82) for v in color))
        tex.inputs["Mortar"].default_value = srgb((200, 196, 188))
        tex.inputs["Scale"].default_value = 1.6
        tex.inputs["Mortar Size"].default_value = 0.015
        co = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(co.outputs["Object"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.8
    elif kind == "wood":
        tex = nt.nodes.new("ShaderNodeTexWave")
        tex.inputs["Scale"].default_value = 0.6
        tex.inputs["Distortion"].default_value = 6
        tex.inputs["Detail"].default_value = 3
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = srgb(tuple(int(v * 0.7) for v in color))
        ramp.color_ramp.elements[1].color = srgb(color)
        co = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(co.outputs["Object"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.7
    else:
        # subtle surface noise so plastic does not look flat
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 3.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.04
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _mats[key] = m
    return m


# ---------------------------------------------------------------- geometry (Roblox coordinates)

def bl(x, y, z):
    return (x, z, y)


def block(size, pos, color, kind="plastic", bevel=0.06):
    sx, sy, sz = size
    bpy.ops.mesh.primitive_cube_add(size=1, location=bl(*pos))
    o = bpy.context.active_object
    o.scale = (sx, sz, sy)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = min(bevel, min(size) / 4)
        mod.segments = 2
    o.data.materials.append(mat(color, kind))
    return o


def cylinder(radius, height, pos, color, kind="plastic"):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=height, vertices=48, location=bl(*pos))
    o = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat(color, kind))
    return o


def truss(pos, height, color=(99, 95, 98)):
    """A Roblox-style truss column: 2x2 studs, four corner rods and cross braces."""
    x, y, z = pos
    for dx in (-0.85, 0.85):
        for dz in (-0.85, 0.85):
            block((0.3, height, 0.3), (x + dx, y + height / 2, z + dz), color, bevel=0.03)
    n = int(height / 2)
    for i in range(n + 1):
        yy = y + i * 2
        for dz in (-0.85, 0.85):
            block((2.0, 0.25, 0.25), (x, yy, z + dz), color, bevel=0.03)
        for dx in (-0.85, 0.85):
            block((0.25, 0.25, 2.0), (x + dx, yy, z), color, bevel=0.03)


def character(pos, facing=0.0, shirt=(52, 142, 64), pants=(13, 105, 172), skin=(245, 205, 48)):
    """Blocky R15-sized figure, 5 studs tall, feet at pos, facing +z rotated by `facing` radians."""
    x, y, z = pos
    parts = [((2, 2, 1), (0, 3, 0), shirt), ((1, 2, 1), (-1.5, 3, 0), skin), ((1, 2, 1), (1.5, 3, 0), skin),
             ((1, 2, 1), (-0.5, 1, 0), pants), ((1, 2, 1), (0.5, 1, 0), pants), ((1.2, 1.2, 1.2), (0, 4.6, 0), skin)]
    objs = []
    for size, (px, py, pz), c in parts:
        rx = px * math.cos(facing) + pz * math.sin(facing)
        rz = -px * math.sin(facing) + pz * math.cos(facing)
        o = block(size, (x + rx, y + py, z + rz), c, bevel=0.12 if size[0] > 1.1 and size[1] < 1.5 else 0.08)
        o.rotation_euler[2] = -facing
        objs.append(o)
    return objs


def path(points, color=(255, 214, 0), spacing=0.7):
    """The route as a trail of glowing dots along a smooth (Catmull-Rom) curve through Roblox-coordinate points."""
    pts = [points[0]] + list(points) + [points[-1]]
    curve = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(20):
            u = k / 20
            curve.append(tuple(0.5 * (2 * b + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u ** 3)
                               for a, b, c, d in zip(p0, p1, p2, p3)))
    curve.append(points[-1])
    m = mat(color, "neon")
    last, acc = None, spacing
    for q in curve:
        if last is not None:
            acc += math.dist(q, last)
        last = q
        if acc >= spacing:
            acc = 0.0
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, segments=12, ring_count=8, location=bl(*q))
            bpy.context.active_object.data.materials.append(m)


def lava(y=-16, size=(26, 30), center=(1, 0), color=(255, 80, 0)):
    return block((size[0], 1, size[1]), (center[0], y, center[1]), color, "lava", bevel=0)


def scenery(seed=1):
    """Far-away floating platforms (other stages) so the course feels like part of an obby."""
    import random
    rng = random.Random(seed)
    cols = [(75, 151, 75), (13, 105, 172), (245, 205, 48), (196, 40, 28), (107, 50, 124), (218, 133, 65)]
    for _ in range(9):
        a = rng.uniform(-1.2, 1.2)
        d = rng.uniform(38, 70)
        block((rng.choice((4, 6, 8)), 2, rng.choice((4, 6, 8))), (math.sin(a) * d, rng.uniform(-8, 10), math.cos(a) * d + 6), rng.choice(cols))


# ---------------------------------------------------------------- scene

def reset(sky=((120, 170, 230), (205, 228, 250)), sun_elev=52, sun_az=35, night=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 48
    sc.eevee.use_gtao = True
    sc.eevee.gtao_distance = 2.0
    sc.eevee.use_soft_shadows = True
    sc.eevee.shadow_cube_size = "1024"
    sc.eevee.shadow_cascade_size = "4096"
    sc.eevee.use_bloom = True
    sc.eevee.bloom_intensity = 0.01
    sc.eevee.bloom_threshold = 1.5
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("sky")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    grad = nt.nodes.new("ShaderNodeTexGradient")
    mapn = nt.nodes.new("ShaderNodeMapping")
    co = nt.nodes.new("ShaderNodeTexCoord")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    mapn.inputs["Rotation"].default_value = (0, math.radians(-90), 0)
    nt.links.new(co.outputs["Generated"], mapn.inputs["Vector"])
    nt.links.new(mapn.outputs["Vector"], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = srgb(sky[1])
    ramp.color_ramp.elements[1].color = srgb(sky[0])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.6 if night else 0.9
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 1.6 if night else 3.2
    if night:
        sun.color = (0.55, 0.6, 1.0)
    sun.angle = math.radians(3)
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(90 - sun_elev), 0, math.radians(sun_az))
    sc.collection.objects.link(so)


def camera(eye, target, lens=24):
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_end = 2000
    o = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(o)
    o.location = bl(*eye)
    d = [t - e for t, e in zip(bl(*target), bl(*eye))]
    import mathutils
    o.rotation_euler = mathutils.Vector(d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o


def render(name, text):
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    with open(os.path.join(OUT, name + ".txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text.strip() + "\n")


# ---------------------------------------------------------------- the classic layout
# start platform: x in [-6, 0], z in [-6, 0]; wall: x in [0, w], z from -L to stickout; landing x in [w, w + 6]

GREY, DARK, STONE = (163, 162, 165), (99, 95, 98), (138, 132, 124)
BLUE, PURPLE, LILAC, RED = (13, 105, 172), (107, 50, 124), (175, 148, 210), (196, 40, 28)
GREEN, YELLOW, ORANGE, WHITE, BLACK = (75, 151, 75), (245, 205, 48), (218, 133, 65), (242, 243, 243), (27, 42, 53)


def wrap_scene(w=1.0, wall_h=14, wall_len=16, stick=0.0, plat=(GREY, GREY), wall_c=DARK, wall_kind="plastic",
               plat_kind="plastic", landing_y=0.0, landing_size=(6, 6), mirror=False, route=True, kill_floor=True):
    s = -1 if mirror else 1
    p0 = block((6, 2, 6), (s * -3, 0, -3), plat[0], plat_kind)
    block((w, wall_h, wall_len + stick), (s * w / 2, 1 + wall_h / 2 - 2, (-wall_len + stick) / 2), wall_c, wall_kind)
    lx, lz = landing_size
    block((lx, 2, lz), (s * (w + lx / 2), landing_y, -lz / 2), plat[1], plat_kind)
    if kill_floor:
        lava(center=(s * (w / 2), 2))
    scenery()
    if route:
        edge = stick
        path([(s * -1.4, 1.3, -1.2), (s * -0.6, 4.5, edge + 1.6), (s * (w / 2), 6.0, edge + 2.4),
              (s * (w + 0.8), 4.5, edge + 1.4), (s * (w + lx / 2), landing_y + 1.3, -lz / 2 + 1.0)])
    return p0


def describe(title, what, sizes, view, note=""):
    return f"""{title}
What it shows: {what}
Sizes (studs): {sizes}
View: {view}
Colours: dark grey = the wall you wrap around; grey = platforms; orange glow below = lava kill floor; yellow line = the route the character's body takes (jump at the edge next to the wall, swing out past the wall's end, curve back in onto the landing).
Scale: the blocky figure is an R15-sized character, about 5 studs tall.
{note}
Rendered reference (Blender, Roblox-style), not a game screenshot."""


PLAYER_VIEW = "player's camera, behind and above the character at the start, looking along the wall"
HIGH_VIEW = "high three-quarter view from in front of the wall's end, so both platforms and the route are visible"
TOP_VIEW = "top-down view"
SIDE_VIEW = "view from the far side, looking back at the wall's end"


def v_player(stick=0.0, w=1.0, mirror=False):
    s = -1 if mirror else 1
    camera((s * -11, 11, -15), (s * (w / 2 + 2), 0, stick + 1.5), lens=26)


def v_high(w=1.0, stick=0.0, mirror=False):
    s = -1 if mirror else 1
    camera((s * -13, 19, stick + 15), (s * (w / 2 + 1.5), -1, stick - 3), lens=26)


def v_top(w=1.0, stick=0.0):
    cd = bpy.data.cameras.new("cam")
    cd.lens = 32
    o = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(o)
    o.location = bl(w / 2 + 1, 40, stick - 3)
    o.rotation_euler = (0, 0, 0)          # straight down, forward (+z in Roblox) is up in the picture
    bpy.context.scene.camera = o


def v_side(w=1.0, stick=0.0):
    camera((w + 10, 9, stick + 16), (w / 2, 1, stick - 2), lens=24)


VARIANTS = []


def variant(f):
    VARIANTS.append(f)
    return f


@variant
def v01():
    reset(); wrap_scene(); character((-2.3, 1, -4.2)); v_player()
    return describe("Wraparound 01: classic 1-stud wall", "The standard wraparound. The start platform ends at the wall's edge; the landing is hidden behind the wall.",
                    "wall 1 thick, 14 tall, 16 long; platforms 6 x 6", PLAYER_VIEW)


@variant
def v02():
    reset(); wrap_scene(); character((-2.3, 1, -4.2)); v_high()
    return describe("Wraparound 02: classic, from above", "The same classic wrap seen from higher up, showing both platforms and the route around the wall's end.",
                    "wall 1 thick, 14 tall, 16 long; platforms 6 x 6", HIGH_VIEW)


@variant
def v03():
    reset(); wrap_scene(); character((-2.3, 1, -4.2)); v_top()
    return describe("Wraparound 03: classic, top-down", "Top-down view of the classic wrap: the route bulges out past the wall's end and curves back onto the landing.",
                    "wall 1 thick, 16 long; platforms 6 x 6", TOP_VIEW)


@variant
def v04():
    reset(); wrap_scene(w=4, wall_c=BLUE); character((-2.3, 1, -4.2)); v_high(w=4)
    return describe("Wraparound 04: 4-stud wall", "A thicker wall: the route must swing further out to get around it.",
                    "wall 4 thick, 14 tall, 16 long; platforms 6 x 6", HIGH_VIEW, "Thicker walls need a wider, longer curve; about 8 studs is near the limit with default physics.")


@variant
def v05():
    reset(); wrap_scene(w=7, wall_c=PURPLE, plat=(LILAC, LILAC)); character((-2.3, 1, -4.2)); v_top(w=7)
    return describe("Wraparound 05: 7-stud wall (hard)", "A very thick wall near the limit of a default jump; the route is a wide arc.",
                    "wall 7 thick, 14 tall, 16 long; platforms 6 x 6", TOP_VIEW, "Measured in Studio: the bot cleared walls up to about 8 studs thick.")


@variant
def v06():
    reset(); wrap_scene(stick=1.0, wall_c=RED); character((-2.3, 1, -4.2)); v_player(stick=1.0)
    return describe("Wraparound 06: stickout 1 stud", "The wall sticks out 1 stud past the platform's edge, so you must travel forward before you can turn.",
                    "wall 1 thick, sticks out 1 past the edge; platforms 6 x 6", PLAYER_VIEW, "A stickout is its own obstacle entry (obstacles.stickout); it is a wrap where the wall extends past the edge.")


@variant
def v07():
    reset(); wrap_scene(stick=2.5, wall_c=RED); character((-2.3, 1, -4.2)); v_side(stick=2.5)
    return describe("Wraparound 07: stickout 2.5 studs", "A large stickout seen from the far side: the wall's end is well past the edge.",
                    "wall 1 thick, sticks out 2.5 past the edge", SIDE_VIEW, "Measured in Studio: the bot cleared stickouts up to 3 studs around a 1-stud wall.")


@variant
def v08():
    reset(); wrap_scene(mirror=True, wall_c=GREEN); character((2.3, 1, -4.2)); v_player(mirror=True)
    return describe("Wraparound 08: left-hand wrap", "The mirror image of the classic wrap: the wall is on your left, so you curve left around it.",
                    "wall 1 thick, 14 tall, 16 long; platforms 6 x 6", PLAYER_VIEW, "Many players find one direction harder; practise both.")


@variant
def v09():
    reset()
    block((6, 2, 6), (-3, 0, -3), GREY); block((6, 2, 6), (3 + 3, 0, -3), GREY); lava(); scenery()
    cylinder(1.5, 16, (1.5, 7, -1.5), STONE)
    path([(-1.4, 1.3, -1.2), (0.2, 4.5, 1.6), (2.2, 5.8, 1.6), (3.6, 4.5, 0.4), (5.5, 1.3, -2.5)])
    character((-2.3, 1, -4.2)); v_high(w=3)
    return describe("Wraparound 09: around a pillar", "A round pillar instead of a wall: you arc around its side.",
                    "pillar 3 across, 16 tall; platforms 6 x 6", HIGH_VIEW, "A wider pillar needs a wider arc, just like a thicker wall.")


@variant
def v10():
    reset(); wrap_scene(w=2, wall_c=STONE, wall_kind="brick", plat=(ORANGE, ORANGE), plat_kind="wood"); character((-2.3, 1, -4.2)); v_player(w=2)
    return describe("Wraparound 10: brick wall, wooden platforms", "The same layout with brick and wood materials, as in many classic obbies. Materials change the look, not the jump.",
                    "wall 2 thick, 14 tall, 16 long; platforms 6 x 6", PLAYER_VIEW)


@variant
def v11():
    reset()
    block((6, 2, 6), (-3, 0, -3), GREY)
    block((1, 14, 16), (0.5, 6, -8), DARK)
    block((3, 2, 1), (0.5, 0, 0.5), YELLOW)           # thin ledge running round the wall's end
    block((1, 2, 4), (1.5, 0, -1.5), YELLOW)
    block((6, 2, 6), (5, 0, -3), GREY); lava(); scenery()
    path([(-1.4, 1.3, -1.2), (-0.5, 1.3, 0.5), (1.4, 1.3, 0.5), (1.5, 1.3, -1.5), (3, 1.3, -2.5)])
    character((-2.3, 1, -4.2)); v_high(w=2)
    return describe("Wraparound 10b: ledge round the corner", "A 1-stud ledge continues round the wall's end, so you can walk round or make a small hop.",
                    "wall 1 thick; ledge 1 wide; platforms 6 x 6", HIGH_VIEW, "With a ledge the wrap becomes a careful walk; without it, you must jump.")


@variant
def v12():
    reset()
    block((6, 2, 6), (-3, 0, -3), GREY)
    block((1, 14, 16), (0.5, 6, -8), DARK)
    block((3, 2, 3), (2.5, 0, -1.5), LILAC)
    block((1, 14, 16), (4.5, 6, -8), PURPLE)
    block((6, 2, 6), (8, 0, -3), GREY); lava(center=(3, 2)); scenery()
    path([(-1.4, 1.3, -1.2), (0.5, 5, 1.6), (2.4, 1.3, -1.2), (3.5, 1.3, -0.8), (4.5, 5, 1.6), (6.5, 1.3, -2)])
    character((-2.3, 1, -4.2)); v_top(w=4)
    return describe("Wraparound 12: two walls in a row", "Two walls one after the other with a small platform between them: two wraps back to back.",
                    "walls 1 thick; middle platform 3 x 3; end platforms 6 x 6", TOP_VIEW, "Land on the small middle platform, line up again, then wrap the second wall.")


@variant
def v13():
    reset()
    block((6, 2, 6), (-3, 0, -3), GREY)
    block((1, 14, 16), (0.5, 6, -8), DARK)
    truss((2, -1, -1.5), 18)
    lava(); scenery()
    path([(-1.4, 1.3, -1.2), (0.4, 4.5, 1.2), (1.6, 5.3, 0.6), (2, 5, -0.4)])
    character((-2.3, 1, -4.2)); v_high(w=3)
    return describe("Wraparound 13: wrap onto a truss", "There is no landing platform: a truss stands behind the wall, and you wrap round and grab it to climb.",
                    "wall 1 thick; truss 2 x 2, 18 tall", HIGH_VIEW, "Holding toward the truss when you touch it makes you climb.")


@variant
def v14():
    reset(); wrap_scene(landing_size=(2, 2), wall_c=BLUE); character((-2.3, 1, -4.2)); v_high()
    return describe("Wraparound 14: wrap onto a 2x2", "The landing behind the wall is a small 2 x 2 block, so the wrap must end precisely.",
                    "wall 1 thick; landing 2 x 2", HIGH_VIEW, "Combines a wrap with a precision jump.")


@variant
def v15():
    reset(); wrap_scene(landing_y=3, wall_c=GREEN); character((-2.3, 1, -4.2)); v_side()
    return describe("Wraparound 15: wrap up", "The landing is 3 studs higher than the start, so you need the top of your jump at the end of the wrap.",
                    "wall 1 thick; landing 3 studs higher", SIDE_VIEW)


@variant
def v16():
    reset(); wrap_scene(landing_y=-5, wall_c=ORANGE); character((-2.3, 1, -4.2)); v_side()
    return describe("Wraparound 16: wrap down", "The landing is 5 studs lower, giving more time in the air: an easier wrap, but do not overshoot.",
                    "wall 1 thick; landing 5 studs lower", SIDE_VIEW)


@variant
def v17():
    reset(); wrap_scene(wall_h=30, wall_len=24, wall_c=PURPLE, plat=(LILAC, LILAC)); character((-2.3, 1, -4.2))
    for i, c in enumerate((PURPLE, LILAC, PURPLE)):
        block((1, 40, 60), (-14 - i * 0.01, 12, 0), c)           # tower side walls
    camera((-5, 7.5, -13), (1, 3, 3), lens=20)
    return describe("Wraparound 17: inside a tower", "A wrap in a tower obby: tall wall, tower side walls nearby, purple theme.",
                    "wall 1 thick, 30 tall, 24 long; platforms 6 x 6", PLAYER_VIEW, "Tall walls hide everything behind them; you have to know where the landing is.")


@variant
def v18():
    reset(sky=((10, 12, 30), (40, 30, 70)), sun_elev=30, night=True)
    wrap_scene(wall_c=(70, 66, 110), plat=((0, 255, 255), (255, 0, 191)), plat_kind="neon", route=False)
    bpy.context.scene.view_settings.exposure = 0.6
    lamp = bpy.data.lights.new("fill", "POINT")
    lamp.energy, lamp.color = 1500, (0.75, 0.8, 1.0)
    lo = bpy.data.objects.new("fill", lamp)
    lo.location = bl(-6, 10, -10)
    bpy.context.scene.collection.objects.link(lo)
    character((-2.3, 1, -4.2)); v_player()
    return describe("Wraparound 18: neon night", "The classic wrap in a dark, neon-lit style. Glowing platforms are still plain solid parts.",
                    "wall 1 thick, 14 tall, 16 long; platforms 6 x 6", PLAYER_VIEW, "Dark scenes make the wall's end hard to judge; watch the platform glow.")


@variant
def v19():
    reset(); wrap_scene(w=2, wall_c=DARK)
    block((0.5, 14, 0.5), (2.25, 6, 0.25), RED, "neon", bevel=0.02)   # kill trim on the wall's end
    character((-2.3, 1, -4.2)); v_player(w=2)
    return describe("Wraparound 19: kill-brick edge", "The wall's end has a red neon kill strip, so you must pass the end without touching it.",
                    "wall 2 thick with a 0.5 kill strip at its end", PLAYER_VIEW, "The kill strip is a special part (foundations.kill_bricks); swing out a little wider.")


@variant
def v20():
    reset(); wrap_scene(w=1, wall_c=DARK, route=False)
    # mid-jump pose: character beside the wall's end, leaning around it
    character((0.4, 4.2, 1.8), facing=math.radians(70)); v_high()
    return describe("Wraparound 20: mid-wrap", "The character in the middle of the wrap: past the wall's end, turning back toward the landing.",
                    "wall 1 thick, 14 tall, 16 long; platforms 6 x 6", HIGH_VIEW, "Shows where the body should be at the top of the jump: just beyond the wall's end.")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    import re
    for i, f in enumerate(VARIANTS, 1):
        if ONLY and i not in ONLY:
            continue
        text = re.sub(r"^Wraparound \w+:", f"Wraparound {i:02d}:", f())
        render(f"wraparound_{i:02d}", text)
