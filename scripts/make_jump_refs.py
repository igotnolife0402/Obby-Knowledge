"""Generate flipbook SVG reference images for every jump technique.

Each flipbook is a grid of numbered frames of the same isometric scene, built
from Roblox-style parts (1 unit = 1 stud) with the classic stud surface
texture. In every frame:

- a blocky R6 character shows where the player is and which way they face
  (the eyes mark the front),
- the jump path is solid purple for the part already travelled and faint for
  the part still to come,
- a caption says what happens in that frame,
- a key strip shows which inputs are held (W A S D, Space, Shift lock) and a
  dial shows how far the camera is turned from the start direction.

Frames are taken at moments in time along the path, so an AI (or a person)
can read the technique step by step instead of guessing from one picture.
Every image gets a same-name .txt description listing the frames, so
scripts/build.py accepts it.

Run:  python scripts/make_jump_refs.py
Writes data/<NN>_<category>/<slug>/images/flip_<name>.svg for whichever
category holds the entry, and removes the older single-view iso_<name> files.
"""
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

S = 13.0                      # pixels per stud
C30 = math.cos(math.radians(30))
PATH_RISE = 3.0               # draw paths at torso height, not feet
JUMP_H = 7.2                  # default JumpHeight in studs
G = 196.2                     # default gravity, studs/s^2
COLS = 3                      # frames per row
FRAME_W = 520                 # pixel width of one frame
BAND = 74                     # caption + input strip height under each frame

# Roblox-like part colours
GREY = "#a3a2a5"      # Medium stone grey
DARK = "#1b2a35"      # dark wall, like the reference screenshot
BLUE = "#0d69ac"      # Bright blue
YELLOW = "#f5cd30"
LIME = "#a4bd47"
ORANGE = "#da8541"
TRUSS = "#7c7d80"
PURPLE = "#8b5cf6"    # path / annotation accent
KEYS = ["W", "A", "S", "D", "Space", "Shift lock"]


def P(x, y, z):
    return ((x - y) * S * C30, (x + y) * S * 0.5 - z * S)


def shade(hex_color, f):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * f))) for c in (r, g, b))


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Box:
    def __init__(self, x0, y0, z0, w, d, h, color, studs=True, opacity=1.0, pattern="studs", dashed=False):
        self.x0, self.y0, self.z0 = x0, y0, z0
        self.x1, self.y1, self.z1 = x0 + w, y0 + d, z0 + h
        self.color, self.studs, self.opacity = color, studs, opacity
        self.pattern, self.dashed = pattern, dashed

    def corners(self):
        return [P(x, y, z) for x in (self.x0, self.x1) for y in (self.y0, self.y1) for z in (self.z0, self.z1)]

    def behind(self, o):
        """True if self must be painted before o (self is farther from the viewer)."""
        e = 1e-6
        return self.x1 <= o.x0 + e or self.y1 <= o.y0 + e or self.z1 <= o.z0 + e

    def svg(self):
        sx, hx = S * C30, S * 0.5
        faces = [
            ((sx, hx, -sx, hx, 0, -self.z1 * S), self.x0, self.y0, self.x1 - self.x0, self.y1 - self.y0, 1.0),
            ((-sx, hx, 0, S, self.x1 * sx, self.x1 * hx), self.y0, -self.z1, self.y1 - self.y0, self.z1 - self.z0, 0.66),
            ((sx, hx, 0, S, -self.y1 * sx, self.y1 * hx), self.x0, -self.z1, self.x1 - self.x0, self.z1 - self.z0, 0.82),
        ]
        op = f' opacity="{self.opacity}"' if self.opacity < 1 else ""
        out = [f"<g{op}>"]
        for m, rx, ry, rw, rh, f in faces:
            mat = f'matrix({m[0]:.3f} {m[1]:.3f} {m[2]:.3f} {m[3]:.3f} {m[4]:.3f} {m[5]:.3f})'
            if self.dashed:
                out.append(f'<g transform="{mat}"><rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" '
                           f'fill="{shade(self.color, f)}" fill-opacity="0.18" stroke="{self.color}" stroke-width="1.6" '
                           f'stroke-dasharray="5 4" vector-effect="non-scaling-stroke"/></g>')
                continue
            out.append(
                f'<g transform="{mat}"><rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="{shade(self.color, f)}"/>'
                + (f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="url(#{self.pattern})"/>' if self.studs else "")
                + f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="{shade(self.color, 0.45)}" '
                f'stroke-width="1" vector-effect="non-scaling-stroke"/></g>')
        out.append("</g>")
        return "\n".join(out)


class Character:
    """Blocky R6 character, feet centred on (x, y, z), facing `yaw` degrees
    (0 = +x, 90 = +y). Parts can rotate freely; the eyes mark the front."""
    # (forward a0, a1, side b0, b1, z0, z1, colour)
    PARTS = [(-.5, .5, -1, 0, 0, 2, "#4b974b"), (-.5, .5, 0, 1, 0, 2, "#4b974b"),
             (-.5, .5, -1, 1, 2, 4, BLUE),
             (-.5, .5, -2, -1, 2, 4, YELLOW), (-.5, .5, 1, 2, 2, 4, YELLOW),
             (-.6, .6, -.6, .6, 4, 5.2, YELLOW)]

    def __init__(self, x, y, z, yaw=0.0, opacity=1.0):
        self.x, self.y, self.z, self.yaw, self.opacity = x, y, z, yaw, opacity
        self.x0, self.x1, self.y0, self.y1, self.z0, self.z1 = x - 1, x + 1, y - 1, y + 1, z, z + 5.2

    def behind(self, o):
        e = 1e-6
        return self.x1 <= o.x0 + e or self.y1 <= o.y0 + e or self.z1 <= o.z0 + e

    def _w(self, a, b, z):
        t = math.radians(self.yaw)
        fx, fy, rx, ry = math.cos(t), math.sin(t), -math.sin(t), math.cos(t)
        return (self.x + a * fx + b * rx, self.y + a * fy + b * ry, self.z + z)

    def corners(self):
        return [P(*self._w(a, b, z)) for a0, a1, b0, b1, z0, z1, _ in self.PARTS
                for a in (a0, a1) for b in (b0, b1) for z in (z0, z1)]

    def svg(self):
        t = math.radians(self.yaw)
        F, R = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))

        def poly(pts, fill):
            d = " ".join("%.1f,%.1f" % P(*p) for p in pts)
            return f'<polygon points="{d}" fill="{fill}" stroke="#1f2937" stroke-opacity="0.55" stroke-width="0.8" stroke-linejoin="round"/>'

        parts = []
        for a0, a1, b0, b1, z0, z1, col in self.PARTS:
            cx, cy, cz = self._w((a0 + a1) / 2, (b0 + b1) / 2, (z0 + z1) / 2)
            out = []
            sides = [((F[0], F[1]), [(a1, b0), (a1, b1)]), ((-F[0], -F[1]), [(a0, b1), (a0, b0)]),
                     ((R[0], R[1]), [(a1, b1), (a0, b1)]), ((-R[0], -R[1]), [(a0, b0), (a1, b0)])]
            for (nx, ny), ((pa, pb), (qa, qb)) in sides:
                if nx + ny <= 1e-6:
                    continue
                f = (0.66 * max(nx, 0) + 0.82 * max(ny, 0)) / (max(nx, 0) + max(ny, 0))
                out.append(poly([self._w(pa, pb, z0), self._w(qa, qb, z0), self._w(qa, qb, z1), self._w(pa, pb, z1)],
                                shade(col, f)))
            out.append(poly([self._w(a0, b0, z1), self._w(a1, b0, z1), self._w(a1, b1, z1), self._w(a0, b1, z1)], col))
            if z0 == 4 and F[0] + F[1] > 1e-6:      # eyes on the visible front of the head
                for b in (-.3, .3):
                    out.append(poly([self._w(.61, b - .1, 4.65), self._w(.61, b + .1, 4.65),
                                     self._w(.61, b + .1, 4.9), self._w(.61, b - .1, 4.9)], "#111827"))
            parts.append((cx + cy + cz * 0.5, "\n".join(out)))
        parts.sort(key=lambda p: p[0])
        op = f' opacity="{self.opacity}"' if self.opacity < 1 else ""
        return f"<g{op}>" + "\n".join(p[1] for p in parts) + "</g>"


def truss(x0, y0, z0, w, d, h):
    return Box(x0, y0, z0, w, d, h, TRUSS, True, 1.0, pattern="truss")


def plat(x, y, w, d, top=0.0, color=GREY, thick=1.0):
    return Box(x, y, top - thick, w, d, thick, color)


# ---------------------------------------------------------------- motion
def jump_arc(p0, p1, apex=JUMP_H, ctrl=None, n=40):
    """Points of a jump from p0 to p1 peaking `apex` studs above the take-off,
    evenly spaced in time. ctrl bends the horizontal path (quadratic Bezier)."""
    z0, z1 = p0[2], p1[2]
    dz, H = z1 - z0, apex
    a = 2 * H + 2 * math.sqrt(max(H * H - H * dz, 0))
    b = a - dz
    pts = []
    for i in range(n + 1):
        s = i / n
        if ctrl:
            x = (1 - s) ** 2 * p0[0] + 2 * (1 - s) * s * ctrl[0] + s * s * p1[0]
            y = (1 - s) ** 2 * p0[1] + 2 * (1 - s) * s * ctrl[1] + s * s * p1[1]
        else:
            x = p0[0] + (p1[0] - p0[0]) * s
            y = p0[1] + (p1[1] - p0[1]) * s
        pts.append((x, y, z0 + a * s - b * s * s))
    return pts


def line(p0, p1, n=20):
    return [tuple(p0[k] + (p1[k] - p0[k]) * i / n for k in range(3)) for i in range(n + 1)]


def fall_arc(p0, p1, n=30):
    """Walk-off: leaves the edge with no upward speed and falls on a half parabola."""
    return [(p0[0] + (p1[0] - p0[0]) * s, p0[1] + (p1[1] - p0[1]) * s, p0[2] + (p1[2] - p0[2]) * s * s)
            for s in (i / n for i in range(n + 1))]


# ---------------------------------------------------------------- scene
class Scene:
    def __init__(self, slug, file, title, subtitle, description):
        self.slug, self.file, self.title, self.subtitle, self.description = slug, file, title, subtitle, description
        self.boxes, self.paths, self.labels, self.dims = [], [], [], []
        self.frames = []

    def add(self, *items):
        for it in items:
            self.boxes.extend(it if isinstance(it, list) else [it])

    def path(self, pts, shadow_z=None):
        self.paths.append((list(pts), shadow_z))

    def dim(self, a, b, text):
        self.dims.append((a, b, text))

    def label(self, p, text, dx=8, dy=-6, anchor="start"):
        self.labels.append((p, text, dx, dy, anchor))

    def frame(self, t, keys, caption, cam=0, yaw=None):
        """t: fraction 0..1 of the whole motion, or an int point index.
        keys: inputs held, e.g. "W Space Shift". cam: camera turn in degrees from the start
        (positive = right). yaw: character facing override in degrees (0 = +x)."""
        self.frames.append((t, keys.split(), caption, cam, yaw))

    # all path points in order, one list, with the segment each belongs to
    def timeline(self):
        pts = []
        for seg, (ps, _) in enumerate(self.paths):
            pts += [(p, seg) for p in ps]
        return pts

    def state(self, t, yaw_override):
        pts = self.timeline()
        n = len(pts) - 1
        i = t if isinstance(t, int) else round(t * n)
        i = max(0, min(n, i))
        (x, y, z), _ = pts[i]
        yaw = yaw_override
        if yaw is None:
            for j in list(range(i, n)) + list(range(i - 1, -1, -1)):
                (ax, ay, _), (bx, by, _) = pts[j][0], pts[j + 1][0]
                if abs(bx - ax) + abs(by - ay) > 1e-3:
                    yaw = math.degrees(math.atan2(by - ay, bx - ax))
                    break
            else:
                yaw = 0
        return i, Character(x, y, z, yaw)

    def ordered(self, boxes):
        pending, out = list(boxes), []
        while pending:
            for b in pending:
                if not any(o is not b and o.behind(b) and not b.behind(o) for o in pending):
                    break
            else:
                b = min(pending, key=lambda q: q.x0 + q.x1 + q.y0 + q.y1 + q.z0)
            pending.remove(b)
            out.append(b)
        return out

    def bounds(self):
        pts = [c for b in self.boxes for c in b.corners()]
        pts += [P(x, y, z + PATH_RISE) for ps, _ in self.paths for x, y, z in ps]
        for t, _, _, _, yaw in self.frames:
            pts += self.state(t, yaw)[1].corners()
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        pad = 26
        return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad

    def frame_body(self, idx, ch):
        o = []
        pts = self.timeline()
        for ps, sz in self.paths:
            if sz is not None:
                d = " ".join(("M" if k == 0 else "L") + "%.1f %.1f" % P(x, y, sz) for k, (x, y, _) in enumerate(ps))
                o.append(f'<path d="{d}" fill="none" stroke="#111827" stroke-opacity="0.2" stroke-width="2" stroke-dasharray="2 4"/>')
        for b in self.ordered(self.boxes + [ch]):
            o.append(b.svg())

        def d_of(seq):
            return " ".join(("M" if k == 0 else "L") + "%.1f %.1f" % P(x, y, z + PATH_RISE) for k, (x, y, z) in enumerate(seq))

        # future part: faint, with the arrow at the very end
        for seg in range(len(self.paths)):
            fut = [p for k, (p, s) in enumerate(pts) if s == seg and k >= idx]
            if len(fut) > 1:
                o.append(f'<path d="{d_of(fut)}" fill="none" stroke="{PURPLE}" stroke-opacity="0.35" stroke-width="2.4" '
                         f'stroke-dasharray="6 5" stroke-linecap="round" marker-end="url(#arrowf)"/>')
        # travelled part: solid
        for seg in range(len(self.paths)):
            past = [p for k, (p, s) in enumerate(pts) if s == seg and k <= idx]
            if len(past) > 1:
                o.append(f'<path d="{d_of(past)}" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-opacity="0.85"/>')
                o.append(f'<path d="{d_of(past)}" fill="none" stroke="{PURPLE}" stroke-width="3.2" stroke-linecap="round"/>')
        for a, b, text in self.dims:
            ax, ay = P(*a)
            bx, by = P(*b)
            o.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="#111827" stroke-width="1.4" '
                     f'marker-start="url(#tick)" marker-end="url(#tick)"/>')
            o.append(f'<text x="{(ax + bx) / 2:.1f}" y="{(ay + by) / 2 + 15:.1f}" text-anchor="middle" font-size="12" '
                     f'font-weight="600" fill="#111827" stroke="#fff" stroke-width="3.5" paint-order="stroke">{esc(text)}</text>')
        for p, text, dx, dy, anchor in self.labels:
            x, y = P(*p)
            o.append(f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" text-anchor="{anchor}" font-size="12" font-weight="600" '
                     f'fill="#1f2937" stroke="#fff" stroke-width="3.5" paint-order="stroke">{esc(text)}</text>')
        return "\n".join(o)

    def hud(self, x, y, w, num, keys, caption, cam):
        o = [f'<rect x="{x}" y="{y}" width="{w}" height="{BAND}" fill="#fff"/>',
             f'<circle cx="{x + 22}" cy="{y + 22}" r="14" fill="{PURPLE}"/>',
             f'<text x="{x + 22}" y="{y + 27}" text-anchor="middle" font-size="15" font-weight="800" fill="#fff">{num}</text>',
             f'<text x="{x + 44}" y="{y + 27}" font-size="15" font-weight="700" fill="#111827">{esc(caption)}</text>']
        kx = x + 12
        held = {k.lower() for k in keys}
        for k in KEYS:
            on = k.lower() in held or (k == "Shift lock" and "shift" in held)
            kw = 26 if len(k) == 1 else (54 if k == "Space" else 78)
            o.append(f'<rect x="{kx}" y="{y + 42}" width="{kw}" height="24" rx="5" fill="{PURPLE if on else "#f3f4f6"}" '
                     f'stroke="{"#5b21b6" if on else "#d1d5db"}" stroke-width="1.5"/>')
            o.append(f'<text x="{kx + kw / 2}" y="{y + 58}" text-anchor="middle" font-size="12" font-weight="700" '
                     f'fill="{"#fff" if on else "#9ca3af"}">{k}</text>')
            kx += kw + 6
        # camera dial: arrow = camera direction relative to the start direction (up)
        cx, cy, r = x + w - 34, y + 46, 18
        a = math.radians(cam)
        ex, ey = cx + math.sin(a) * (r - 3), cy - math.cos(a) * (r - 3)
        o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#f9fafb" stroke="#d1d5db" stroke-width="1.5"/>')
        o.append(f'<line x1="{cx}" y1="{cy}" x2="{cx}" y2="{cy - r + 3}" stroke="#d1d5db" stroke-width="2"/>')
        o.append(f'<line x1="{cx}" y1="{cy}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{PURPLE if cam else "#6b7280"}" '
                 f'stroke-width="3" stroke-linecap="round" marker-end="url(#arrows)"/>')
        o.append(f'<text x="{cx - r - 6}" y="{cy + 5}" text-anchor="end" font-size="11.5" font-weight="600" fill="#374151">'
                 f'cam {"+" if cam > 0 else ""}{cam}°</text>')
        return "\n".join(o)

    def minimap(self, x, y, size, idx, ch):
        """Top-down plan of the scene (x to the right, y downward) so curved paths read clearly."""
        xs = [v for b in self.boxes for v in (b.x0, b.x1)] + [p[0] for ps, _ in self.paths for p in ps]
        ys = [v for b in self.boxes for v in (b.y0, b.y1)] + [p[1] for ps, _ in self.paths for p in ps]
        x0, x1, y0, y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
        k = (size - 22) / max(x1 - x0, y1 - y0)
        ox = x + (size - (x1 - x0) * k) / 2 - x0 * k
        oy = y + 16 + (size - 22 - (y1 - y0) * k) / 2 - y0 * k

        def q(px, py):
            return ox + px * k, oy + py * k
        o = [f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="8" fill="#fff" fill-opacity="0.92" stroke="#9ca3af"/>',
             f'<text x="{x + 8}" y="{y + 13}" font-size="10.5" font-weight="700" fill="#6b7280">TOP VIEW</text>']
        for b in sorted(self.boxes, key=lambda b: b.z1):
            if isinstance(b, Character) or (b.x1 - b.x0) * (b.y1 - b.y0) < 0.3 and b.color == ORANGE and not b.studs:
                continue
            ax, ay = q(b.x0, b.y0)
            w, h = (b.x1 - b.x0) * k, (b.y1 - b.y0) * k
            if b.dashed or b.opacity < 1:
                o.append(f'<rect x="{ax:.1f}" y="{ay:.1f}" width="{w:.1f}" height="{h:.1f}" fill="none" stroke="{b.color}" '
                         f'stroke-width="1.5" stroke-dasharray="3 2"/>')
            else:
                o.append(f'<rect x="{ax:.1f}" y="{ay:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{b.color}" '
                         f'stroke="{shade(b.color, 0.5)}" stroke-width="0.8"/>')
        pts = self.timeline()
        for seg in range(len(self.paths)):
            for part, style in ((lambda kk: kk >= idx, 'stroke-opacity="0.4" stroke-dasharray="3 3"'), (lambda kk: kk <= idx, "")):
                seq = [p for kk, (p, s) in enumerate(pts) if s == seg and part(kk)]
                if len(seq) > 1:
                    d = " ".join(("M" if i == 0 else "L") + "%.1f %.1f" % q(px, py) for i, (px, py, _) in enumerate(seq))
                    o.append(f'<path d="{d}" fill="none" stroke="{PURPLE}" stroke-width="2.2" {style}/>')
        cx, cy = q(ch.x, ch.y)
        a = math.radians(ch.yaw)
        o.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{cx + math.cos(a) * 11:.1f}" y2="{cy + math.sin(a) * 11:.1f}" '
                 f'stroke="#111827" stroke-width="2.2" marker-end="url(#arrowk)"/>')
        o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="{YELLOW}" stroke="#111827" stroke-width="1.5"/>')
        return "\n".join(o)

    def render(self):
        minx, miny, maxx, maxy = self.bounds()
        vw, vh = maxx - minx, maxy - miny
        fh = FRAME_W * vh / vw
        if fh > FRAME_W * 0.95:              # keep very tall scenes from getting huge
            fh = FRAME_W * 0.95
        n = len(self.frames)
        cols = min(COLS, n)
        rows = math.ceil(n / cols)
        gap, head = 10, 70
        W = cols * FRAME_W + (cols + 1) * gap
        H = head + rows * (fh + BAND) + (rows + 1) * gap
        o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}" '
             f'font-family="Segoe UI, Arial, sans-serif">',
             f"<title>{esc(self.title)} (flipbook)</title>",
             f"<desc>{esc(self.description_full())}</desc>",
             """<defs>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe3f5"/><stop offset="1" stop-color="#f4f7fb"/></linearGradient>
<pattern id="studs" patternUnits="userSpaceOnUse" width="1" height="1">
  <rect x="0.2" y="0.2" width="0.6" height="0.6" rx="0.07" fill="#000" fill-opacity="0.16"/>
  <rect x="0.27" y="0.27" width="0.46" height="0.46" rx="0.05" fill="#000" fill-opacity="0.07"/>
  <path d="M0.2 0.8 H0.8 V0.2" fill="none" stroke="#fff" stroke-opacity="0.13" stroke-width="0.05"/>
</pattern>
<pattern id="truss" patternUnits="userSpaceOnUse" width="2" height="2">
  <rect width="2" height="2" fill="#000" fill-opacity="0.05"/>
  <path d="M0 0 L2 2 M2 0 L0 2" stroke="#2b2c2e" stroke-width="0.22"/>
  <rect x="0.08" y="0.08" width="1.84" height="1.84" fill="none" stroke="#2b2c2e" stroke-width="0.25"/>
</pattern>
<marker id="arrowf" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="6" markerHeight="6" orient="auto">
  <path d="M0 0 L10 5 L0 10 z" fill="#8b5cf6" fill-opacity="0.5"/></marker>
<marker id="arrows" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="4" markerHeight="4" orient="auto">
  <path d="M0 0 L10 5 L0 10 z" fill="#8b5cf6"/></marker>
<marker id="arrowk" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="4" markerHeight="4" orient="auto">
  <path d="M0 0 L10 5 L0 10 z" fill="#111827"/></marker>
<marker id="tick" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto">
  <path d="M5 0 V10" stroke="#111827" stroke-width="2"/></marker>
</defs>""",
             f'<rect width="{W:.0f}" height="{H:.0f}" fill="#e5e7eb"/>',
             f'<text x="{gap + 6}" y="34" font-size="24" font-weight="800" fill="#111827">{esc(self.title)}</text>',
             f'<text x="{gap + 6}" y="57" font-size="14" fill="#374151">{esc(self.subtitle)} · frames read left to right, '
             f'top to bottom</text>']
        self.resolve_cams()
        for k, (t, keys, caption, cam, yaw) in enumerate(self.frames):
            r, c = divmod(k, cols)
            fx = gap + c * (FRAME_W + gap)
            fy = head + gap + r * (fh + BAND + gap)
            idx, ch = self.state(t, yaw)
            o.append(f'<rect x="{fx}" y="{fy:.1f}" width="{FRAME_W}" height="{fh:.1f}" fill="url(#sky)"/>')
            o.append(f'<svg x="{fx}" y="{fy:.1f}" width="{FRAME_W}" height="{fh:.1f}" '
                     f'viewBox="{minx:.1f} {miny:.1f} {vw:.1f} {vh:.1f}" preserveAspectRatio="xMidYMid meet">')
            o.append(f'<rect x="{minx:.1f}" y="{miny:.1f}" width="{vw:.1f}" height="{vh:.1f}" fill="url(#sky)"/>')
            o.append(self.frame_body(idx, ch))
            o.append("</svg>")
            o.append(self.minimap(fx + FRAME_W - 178, fy + 8, 170, idx, ch))
            o.append(self.hud(fx, fy + fh, FRAME_W, k + 1, keys, caption, cam))
        o.append("</svg>")
        return "\n".join(o)

    def resolve_cams(self):
        """cam="auto": camera turn = the character's turn since frame 1 (with shift lock the
        body follows the camera). Positive = clockwise in the top view."""
        start = self.state(self.frames[0][0], self.frames[0][4])[1].yaw
        out = []
        for t, keys, caption, cam, yaw in self.frames:
            if cam == "auto":
                d = (self.state(t, yaw)[1].yaw - start + 180) % 360 - 180
                cam = int(round(d / 5) * 5)
            out.append((t, keys, caption, cam, yaw))
        self.frames = out

    def description_full(self):
        self.resolve_cams()
        steps = []
        for k, (_, keys, caption, cam, _) in enumerate(self.frames):
            held = ", ".join(keys) if keys else "nothing"
            cam_t = f"; camera turned {cam} degrees from the start" if cam else ""
            steps.append(f"Frame {k + 1}: {caption} (held: {held}{cam_t}).")
        return (f"Flipbook of {len(self.frames)} frames, left to right then top to bottom, of the same isometric scene. "
                + self.description + " In each frame the character shows where the player is and which way they face "
                "(the eyes mark the front), the solid purple line is the path already travelled and the faint dashed "
                "line is the path still to come; the top-view inset shows the same path from above with the player as a dot and arrow; the key strip shows held inputs and the dial shows the camera turn from the start direction (positive = turned right, clockwise in the top view; negative = turned left). "
                + " ".join(steps))


# ---------------------------------------------------------------- scenes
def wallhop_path():
    """Physics-timed wallhop: jump into the wall, hop again on the way down, climb on top."""
    v = math.sqrt(2 * G * JUMP_H)
    dt = 0.02
    first = []
    t = 0.0
    while True:
        z = v * t - G * t * t / 2
        if t > v / G and z <= 5.5:
            break
        x = 1.6 - min(t / 0.15, 1) * 0.6           # pressed into the wall face
        first.append((x, 6.2, z))
        t += dt
    hop_z = first[-1][2]
    second, t = [], dt
    while True:
        z = hop_z + v * t - G * t * t / 2
        x = 1.0 if z < 11.3 and t < v / G else max(-3.0, 1.0 - (t - v / G + 0.06) * 26)
        if t > v / G and z <= 11:
            second.append((x, 6.2 - (1.0 - x) * 0.5, 11))
            break
        second.append((x, 6.2 - (1.0 - x) * 0.5, z))
        t += dt
    return first, second


def scenes():
    out = []

    s = Scene("normal_jump", "flip_normal_jump.svg", "Normal jump", "4 stud gap, same height",
              "Two grey 6x6 stud platforms at the same height with a 4 stud gap; a standard jump peaks about 7.2 studs "
              "above take-off.")
    s.add(plat(0, 0, 6, 6), plat(10, 0, 6, 6, color=BLUE))
    s.path(jump_arc((3, 3, 0), (12.5, 3, 0)), shadow_z=0)
    s.dim((6, 6.6, 0), (10, 6.6, 0), "4 studs")
    s.frame(0.0, "W", "Hold W toward the gap")
    s.frame(0.12, "W Space", "Press Space near the edge")
    s.frame(0.5, "W", "Peak, about 7.2 studs up")
    s.frame(0.8, "W", "Keep W while falling")
    s.frame(1.0, "", "Land, let go of W")
    out.append(s)

    s = Scene("long_jump", "flip_long_jump.svg", "Long jump", "8 stud gap: full speed, jump on the last stud",
              "A grey start platform and a blue target with an 8 stud gap. At default WalkSpeed 16 and JumpHeight 7.2 a "
              "flat jump covers only about 8.7 studs, so the take-off must be from the very edge at full speed.")
    s.add(plat(0, 0, 8, 6), plat(16, 0, 6, 6, color=BLUE))
    run = line((3, 3, 0), (7.8, 3, 0), 8)
    s.path(run[:-1] + jump_arc((7.8, 3, 0), (17.0, 3, 0)), shadow_z=0)
    s.dim((8, 6.6, 0), (16, 6.6, 0), "8 studs")
    s.frame(0.0, "W", "Run at full speed")
    s.frame(0.15, "W Space", "Jump on the last stud")
    s.frame(0.55, "W", "Peak above the gap")
    s.frame(0.88, "W", "Only just clears the edge")
    s.frame(1.0, "", "Land on the far edge")
    out.append(s)

    s = Scene("corner_jump", "flip_corner_jump.svg", "Corner jump", "Offset platforms: corner to corner",
              "Two 6x6 platforms that do not line up; the target is offset diagonally, so the shortest jump is from the "
              "near corner of the start to the near corner of the target, about 5 studs.")
    s.add(plat(0, 0, 6, 6), plat(10, -9, 6, 6, color=BLUE))
    s.path(line((2.5, 3, 0), (5.3, 0.7, 0), 6)[:-1] + jump_arc((5.3, 0.7, 0), (11.8, -4.8, 0)), shadow_z=0)
    s.dim((6, 0, 0), (10, -3, 0), "5 studs corner to corner")
    s.frame(0.0, "W", "Walk to the corner")
    s.frame(0.14, "W Space", "Jump diagonally off the corner")
    s.frame(0.55, "W", "Aim at the far corner")
    s.frame(1.0, "", "Land on the corner")
    out.append(s)

    s = Scene("jump_up", "flip_jump_up.svg", "Jump up", "Target 4 studs higher",
              "A grey platform and a blue pillar whose top is 4 studs higher, 3 studs away. Landing higher means less "
              "air time and less forward distance than a flat jump.")
    s.add(plat(0, 0, 6, 6), Box(9, 0, -6, 6, 6, 10, BLUE))
    s.path(jump_arc((4.5, 3, 0), (11, 3, 4)))
    s.dim((6, 6.6, 0), (9, 6.6, 0), "3 studs")
    s.dim((15.6, 6.6, 0), (15.6, 6.6, 4), "+4 up")
    s.frame(0.0, "W", "Walk up to the edge")
    s.frame(0.12, "W Space", "Jump")
    s.frame(0.55, "W", "Peak above the higher top")
    s.frame(1.0, "", "Land 4 studs higher")
    out.append(s)

    s = Scene("jump_down", "flip_jump_down.svg", "Jump down", "Target 10 studs lower and 11 studs away",
              "A grey platform and a blue platform 10 studs lower and 11 studs away. The long fall gives extra air time, "
              "so a gap wider than the flat-jump limit can be crossed.")
    s.add(plat(0, 0, 6, 6), plat(17, 0, 6, 6, top=-10, color=BLUE))
    s.path(jump_arc((4.5, 3, 0), (19, 3, -10)))
    s.dim((6, 6.6, -10), (17, 6.6, -10), "11 studs")
    s.frame(0.0, "W", "Run at the edge")
    s.frame(0.1, "W Space", "Jump")
    s.frame(0.4, "W", "Peak, then a long fall")
    s.frame(0.75, "W", "Keep W: fall time adds distance")
    s.frame(1.0, "", "Land 10 studs lower")
    out.append(s)

    s = Scene("walk_off", "flip_walk_off.svg", "Walk off", "Do not jump: drop onto the part below",
              "A grey upper platform and a blue platform 8 studs below, just past the edge. Jumping would carry the "
              "player over it, so the player walks off and drops.")
    s.add(plat(0, 0, 8, 6), plat(9, 0, 5, 6, top=-8, color=BLUE))
    s.path(line((3, 3, 0), (8, 3, 0), 12)[:-1] + fall_arc((8, 3, 0), (11, 3, -8), 16))
    s.dim((14.6, 6.6, -8), (14.6, 6.6, 0), "8 down")
    s.frame(0.0, "W", "Walk forward, no jump")
    s.frame(0.4, "W", "Step off the edge")
    s.frame(0.75, "", "Let go of W, drop")
    s.frame(1.0, "", "Land on the lower part")
    out.append(s)

    s = Scene("headhitter", "flip_headhitter.svg", "Headhitter", "Ceiling 7 studs up over the gap",
              "Two platforms with a 4 stud gap under a dark ceiling slab whose underside is 7 studs above the floor. The "
              "head hits the ceiling, so the jump stays low and short.")
    s.add(plat(0, 0, 6, 6), plat(10, 0, 6, 6, color=BLUE), Box(2, 0, 7, 10, 6, 1, DARK, opacity=0.6))
    s.path(line((3, 3, 0), (5.6, 3, 0), 5)[:-1] + jump_arc((5.6, 3, 0), (11.5, 3, 0), apex=1.6, n=24))
    s.dim((12.6, 6.6, 0), (12.6, 6.6, 7), "7 studs")
    s.frame(0.0, "W", "Full speed under the ceiling")
    s.frame(0.2, "W Space", "Jump from the very edge")
    s.frame(0.55, "W", "Head bonks: arc stays low")
    s.frame(1.0, "", "Land just over the edge")
    out.append(s)

    s = Scene("precision_jump", "flip_precision_jump.svg", "Precision jump", "1x1 stud target",
              "A grey platform and a single 1x1 stud part 4 studs away. The player must release W before landing so they "
              "stop on the tiny part instead of sliding off.")
    s.add(plat(0, 0, 6, 6), Box(10, 2.5, -1, 1, 1, 1, ORANGE))
    s.path(jump_arc((4.5, 3, 0), (10.5, 3, 0)), shadow_z=0)
    s.dim((6, 6.6, 0), (10, 6.6, 0), "4 studs")
    s.frame(0.0, "W", "Walk to the edge")
    s.frame(0.15, "W Space", "Short jump")
    s.frame(0.6, "W", "Line up over the 1x1")
    s.frame(0.85, "", "Release W before landing")
    s.frame(1.0, "", "Stop on the 1x1")
    out.append(s)

    s = Scene("tightrope", "flip_tightrope.svg", "Tightrope", "0.5 stud wide, 20 stud long beam",
              "A grey start and a blue end platform joined by a 20 stud long, 0.5 stud wide beam. Keep the camera straight "
              "behind the character (shift lock helps) and hold only W.")
    s.add(plat(0, 0, 6, 6), Box(6, 2.75, -0.5, 20, 0.5, 0.5, ORANGE), plat(26, 0, 6, 6, color=BLUE))
    s.path(line((3, 3, 0), (29, 3, 0), 30))
    s.dim((6, 6.6, 0), (26, 6.6, 0), "20 studs")
    s.frame(0.0, "W Shift", "Shift lock on, camera straight")
    s.frame(0.3, "W Shift", "Step onto the beam")
    s.frame(0.6, "W Shift", "Only W: no A or D")
    s.frame(1.0, "Shift", "Reach the end")
    out.append(s)

    s = Scene("chain_jumps", "flip_chain_jumps.svg", "Chain jumps", "Small parts in a row",
              "Five small 3x3 parts in a zig-zag at slightly different heights. The player keeps holding W and jumps "
              "again as soon as they land, keeping a rhythm.")
    parts = [(0, 0, 0), (7, 2.5, 1), (14, 0, 0), (21, 2.5, 2), (28, 0, 1)]
    for (x, y, z), c in zip(parts, [GREY, YELLOW, LIME, YELLOW, BLUE]):
        s.add(plat(x, y, 3, 3, top=z, color=c))
    allp = []
    for (x, y, z), (x2, y2, z2) in zip(parts, parts[1:]):
        allp += jump_arc((x + 1.5, y + 1.5, z), (x2 + 1.5, y2 + 1.5, z2), n=20)[(1 if allp else 0):]
    s.path(allp)
    s.frame(0, "W Space", "Jump 1")
    s.frame(10, "W", "In the air")
    s.frame(20, "W Space", "Land and jump again at once")
    s.frame(40, "W Space", "Land and jump again")
    s.frame(60, "W Space", "Keep the rhythm")
    s.frame(80, "", "Last part")
    out.append(s)

    s = Scene("leap_of_faith", "flip_leap_of_faith.svg", "Leap of faith", "Landing hidden below the edge",
              "The landing part is 14 studs lower and 8 studs ahead, drawn as a dashed outline because it cannot be seen "
              "from the start.")
    s.add(plat(0, 0, 7, 6), Box(14, 0, -15, 6, 6, 1, BLUE, dashed=True))
    s.path(jump_arc((5, 3, 0), (16.5, 3, -14)))
    s.label((17, 0, -12), "hidden landing", dx=12)
    s.frame(0.0, "W", "Edge: the landing can't be seen")
    s.frame(0.1, "W Space", "Jump out blind")
    s.frame(0.5, "W", "Trust the route")
    s.frame(1.0, "", "Land on the hidden part")
    out.append(s)

    s = Scene("wraparound", "flip_wraparound.svg", "Wraparound", "Wall flush with the platform edges",
              "A grey start and a blue target separated by a tall dark 1 stud thick wall flush with both platform edges. "
              "The player jumps out past the wall's end and curves around it in mid-air, steering with the camera "
              "(shift lock) while holding W.")
    s.add(plat(0, 0, 6, 6), Box(6, 0, -1, 1, 6, 11, DARK), plat(7, 0, 6, 6, color=BLUE))
    s.path(line((3, 3, 0), (5, 5.2, 0), 5)[:-1] + jump_arc((5, 5.2, 0), (9.5, 3.5, 0), ctrl=(6.5, 10.5)))
    s.frame(0.0, "W Shift", "Walk to the front corner")
    s.frame(0.12, "W Space Shift", "Jump out past the wall end", cam="auto")
    s.frame(0.5, "W Shift", "Turn the camera around the end", cam="auto")
    s.frame(0.78, "W Shift", "Keep turning toward the target", cam="auto")
    s.frame(1.0, "Shift", "Land behind the wall", cam="auto")
    out.append(s)

    s = Scene("stickout", "flip_stickout_3stud.svg", "Stickout (3 stud)", "Wall sticks out 3 studs past the edges",
              "A harder wraparound: the dark wall between the grey start and the blue target sticks out 3 studs past the "
              "platform edges, so the player must travel a wide curve around its end.")
    s.add(plat(0, 0, 6, 6), Box(6, 0, -1, 1, 9, 11, DARK), plat(7, 0, 6, 6, color=BLUE))
    s.path(line((3, 3, 0), (5, 5.4, 0), 5)[:-1] + jump_arc((5, 5.4, 0), (9.5, 4.2, 0), ctrl=(6.5, 15.5)))
    s.dim((7.4, 6, 0), (7.4, 9, 0), "3 stud stickout")
    s.frame(0.0, "W Shift", "Walk to the front corner")
    s.frame(0.12, "W Space Shift", "Jump far out past the stickout", cam="auto")
    s.frame(0.5, "W Shift", "Swing around its end", cam="auto")
    s.frame(0.8, "W Shift", "Turn back in", cam="auto")
    s.frame(1.0, "Shift", "Land behind the wall", cam="auto")
    out.append(s)

    s = Scene("wallhop", "flip_wallhop.svg", "Wallhop", "Second jump off a wall edge: 11 stud ledge, one jump reaches 7.2",
              "A grey floor and a dark wall 11 studs tall with a blue top, higher than one 7.2 stud jump. The player "
              "jumps into the wall near its edge; on the way down they turn the camera about 45 degrees with shift lock "
              "so the body rotates into the wall, which lets the Humanoid jump again, then turn back and land on top.")
    s.add(plat(0, 0, 7, 7), Box(-6, 0, -1, 6, 7, 11, DARK), plat(-6, 0, 6, 7, top=11, color=BLUE))
    first, second = wallhop_path()
    s.path(first)
    s.path(second)
    s.dim((7.6, -0.6, 0), (7.6, -0.6, 11), "11 studs")
    n1 = len(first)
    peak = max(range(n1), key=lambda i: first[i][2])
    s.frame(0, "W Shift", "Face the wall edge, shift lock on", yaw=180)
    s.frame(peak // 2, "W Space Shift", "Jump into the wall", yaw=180)
    s.frame(peak, "W Shift", "Peak: 7.2 studs, too low", yaw=180)
    s.frame(n1 - 1, "W Space Shift", "Falling: turn 45° into wall + jump", cam=45, yaw=225)
    s.frame(n1 + 6, "W Shift", "Turn back: second jump rises", yaw=180)
    s.frame(n1 + len(second) - 1, "W Shift", "Land on top of the wall", yaw=180)
    out.append(s)

    s = Scene("truss_jump", "flip_truss_jump.svg", "Truss jump", "Jump off a truss to a platform 6 studs away",
              "A vertical grey lattice truss 2x2 studs wide and 18 studs tall, and a blue platform 6 studs away at the "
              "player's height. The player turns to face the platform, then jumps off the truss.")
    s.add(plat(-2, -2, 6, 6), truss(0, 0, 0, 2, 2, 18), plat(8, -1, 6, 4, top=9, color=BLUE))
    s.path(line((2.5, 1, 4), (2.5, 1, 7), 6)[:-1] + jump_arc((2.5, 1, 7), (10.5, 1, 9)))
    s.dim((2, 3.6, 9), (8, 3.6, 9), "6 studs")
    s.frame(0, "W", "Climb the truss (W into it)", yaw=180)
    s.frame(5, "", "Turn the camera to the platform", cam=180, yaw=0)
    s.frame(8, "W Space", "Jump off toward it", cam=180)
    s.frame(0.6, "W", "Fly across", cam=180)
    s.frame(1.0, "", "Land on the platform", cam=180)
    out.append(s)

    s = Scene("truss_flick", "flip_truss_flick.svg", "Truss flick", "Launch sideways off a truss",
              "A vertical grey truss with the player on its front, and a blue platform off to the side that a normal "
              "truss jump cannot reach. Turning the camera about 90 degrees and toggling shift lock while jumping flings "
              "the player sideways.")
    s.add(plat(-2, -2, 6, 6), truss(0, 0, 0, 2, 2, 18), plat(1, 9, 6, 6, top=9, color=BLUE))
    s.path(line((2.5, 1, 4), (2.5, 1, 7), 6)[:-1] + jump_arc((2.5, 1, 7), (3.8, 11.5, 9), ctrl=(4.5, 4)))
    s.frame(0, "W", "Climb the truss", yaw=180)
    s.frame(5, "W Shift", "Shift lock on", yaw=180)
    s.frame(7, "W Space Shift", "Camera 90° + toggle shift lock + jump", cam=90)
    s.frame(0.6, "W", "Flung sideways", cam=90)
    s.frame(1.0, "", "Land on the side platform", cam=90)
    out.append(s)

    s = Scene("truss_glide", "flip_truss_glide.svg", "Truss glide", "Move sideways along a horizontal truss",
              "A 16 stud horizontal grey truss above a gap between a grey and a blue platform. The player holds onto "
              "its side and moves sideways along it, then lets go over the blue platform.")
    s.add(plat(-6, 0, 6, 6), truss(0, 1, 4, 16, 2, 2), plat(16, 0, 6, 6, color=BLUE))
    s.path(line((3, 3.5, 2.5), (15.5, 3.5, 2.5), 20)[:-1] + fall_arc((15.5, 3.5, 2.5), (18, 3.5, 0), 10))
    s.dim((0, 3.6, 7), (16, 3.6, 7), "16 stud truss")
    s.frame(0, "W", "Grab the side of the truss", yaw=270)
    s.frame(8, "W A", "Hold W into it + strafe sideways", yaw=270)
    s.frame(19, "W A", "Reach the far end", yaw=270)
    s.frame(1.0, "", "Let go, drop onto the platform", yaw=270)
    out.append(s)

    s = Scene("ladder_flick", "flip_ladder_flick.svg", "Ladder flick", "Launch up past the ladder top",
              "A dark wall with a ladder ending 10 studs up and a blue ledge on top of the wall at 14 studs, too high to "
              "climb to. A fast camera flick plus jump while climbing launches the player up past the ladder top.")
    s.add(plat(0, -2, 8, 10), Box(-2, 0, -1, 2, 6, 15, DARK), plat(-8, 0, 6, 6, top=14, color=BLUE))
    for z in range(1, 11):
        s.add(Box(0, 2, z - 0.2, 0.4, 2, 0.2, ORANGE, studs=False))
    s.add(Box(0, 1.8, 0, 0.4, 0.2, 10.2, ORANGE, studs=False), Box(0, 4, 0, 0.4, 0.2, 10.2, ORANGE, studs=False))
    s.path(line((1.2, 3, 1), (1.2, 3, 5), 8)[:-1] + jump_arc((1.2, 3, 5), (-4.5, 3, 14), apex=11))
    s.dim((0.8, 6.6, 0), (0.8, 6.6, 10), "ladder 10")
    s.frame(0, "W", "Climb the ladder", yaw=180)
    s.frame(7, "W Space Shift", "Flick the camera + jump", cam=90, yaw=90)
    s.frame(0.45, "W", "Launched upward", cam=0, yaw=180)
    s.frame(0.75, "W", "Above the ladder top", yaw=180)
    s.frame(1.0, "", "Land on the ledge", yaw=180)
    out.append(s)

    s = Scene("flick", "flip_flick.svg", "Flick", "Mid-air camera snap turns the character",
              "The player runs straight off the grey platform, then in mid-air snaps the camera 90 degrees with shift "
              "lock on, which instantly turns the character, and lands on the blue platform off to the side.")
    s.add(plat(0, 0, 6, 5), plat(9, 8, 6, 6, color=BLUE))
    a = jump_arc((3, 4.5, 0), (12, 11, 0), n=40)
    k = 20
    bend = [(3, 4.5 + 6.5 * i / k, z) if i <= k else (3 + 9 * (i - k) / (40 - k), 11, z) for i, (_, _, z) in enumerate(a)]
    s.path(line((3, 1.5, 0), (3, 4.5, 0), 5)[:-1] + bend, shadow_z=0)
    s.frame(0.0, "W Shift", "Shift lock on, run straight")
    s.frame(0.12, "W Space Shift", "Jump off the edge")
    s.frame(0.56, "W Shift", "Mid-air: snap the camera 90° to the target", cam="auto")
    s.frame(0.75, "W Shift", "Character now flies at the target", cam="auto")
    s.frame(1.0, "Shift", "Land on the side platform", cam="auto")
    out.append(s)

    return out


# where an image goes until its own entry exists
FALLBACK = {"stickout": "wraparound"}


def main():
    for old in DATA.glob("*/*/images/iso_*"):
        old.unlink()
    for sc in scenes():
        found = sorted(DATA.glob(f"*/{sc.slug}/entry.json")) or sorted(DATA.glob(f"*/{FALLBACK.get(sc.slug, '')}/entry.json"))
        if not found:
            raise SystemExit(f"no entry folder for '{sc.slug}' under data/")
        img = found[0].parent / "images"
        img.mkdir(parents=True, exist_ok=True)
        (img / sc.file).write_text(sc.render(), encoding="utf-8")
        (img / sc.file).with_suffix(".txt").write_text(sc.description_full() + "\n", encoding="utf-8")
        print("wrote", (img / sc.file).relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
