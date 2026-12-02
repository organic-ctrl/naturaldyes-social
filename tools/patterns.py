"""Pattern of the day: a NEW block-print motif set, repeat layout, border style and paper every day
(user, 2 Dec 2026: "daily same pattern use krna mujhe accha nhi lgta ... daily unique pattern use kro").

Motifs are generated from parameters (families: rosette, booti, keri, lotus, geometric), so the space is
practically endless. Every day's choice is written to data/patterns_used.json, and a new day is regenerated until
its main motif AND its whole combination differ from every earlier day.

  python3 tools/patterns.py 2026-12-03                  -> pick + register the day's theme, print it
  python3 tools/patterns.py 2026-12-03 preview.jpg      -> also save a preview sheet (look at it!)
  python3 tools/patterns.py 2026-12-03 preview.jpg --reroll   -> throw that day's pick away and draw a new one

tools/heritage.py calls theme_for(date) automatically when a spec has "date".
"""
import hashlib, json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USED = os.path.join(ROOT, "data", "patterns_used.json")

FAMILIES = ["rosette", "booti", "keri", "lotus", "geometric"]
PETALS = ["ellipse", "lens", "teardrop", "round", "spade", "heart"]
LAYOUTS = ["halfdrop", "grid", "diagonal", "alternate", "stripes", "scatter", "ogee", "mirror"]
BORDERS = ["motifrow", "mothda", "scallop", "dots", "kangura"]
PAPERS = {"cream": (240, 229, 206), "kraft": (222, 200, 162), "gulabi": (241, 222, 212), "haldi": (243, 228, 186),
          "sage": (225, 228, 206), "khadi": (236, 233, 222), "chai": (230, 212, 186)}


# ------------------------------------------------------------------ parameter generation
def _rosette_params(rng, small=False):
    rings = []
    nr = 1 if small else int(rng.integers(1, 4))
    r_out = 0.46
    n0 = int(rng.choice([4, 5, 6, 8, 10, 12, 16])) if not small else int(rng.choice([4, 5, 6, 8]))
    for k in range(nr):
        r1 = r_out * (1 - 0.32 * k)
        rings.append({"n": n0 if k == 0 else int(rng.choice([n0, n0 // 2 if n0 >= 8 else n0, max(4, n0 - 2)])),
                      "shape": str(rng.choice(PETALS)), "r0": round(float(r1 * rng.uniform(0.25, 0.5)), 3),
                      "r1": round(float(r1), 3), "w": round(float(rng.uniform(0.05, 0.13) * (1 - 0.25 * k)), 3),
                      "off": round(float(rng.choice([0, 0.5])), 2), "hole": str(rng.choice(["none", "vein", "inner"]))})
    return {"family": "rosette", "rings": rings, "centre": str(rng.choice(["dot", "ring", "star", "dots"])),
            "dots": int(rng.choice([0, 0, 8, 12, 16])) if not small else 0}


def gen_params(rng, family=None, small=False):
    fam = family or str(rng.choice(FAMILIES))
    if small or fam == "rosette":
        return _rosette_params(rng, small)
    if fam == "booti":
        return {"family": "booti", "pairs": int(rng.integers(1, 4)), "leaf": str(rng.choice(["lens", "teardrop", "ellipse"])),
                "angle": round(float(rng.uniform(35, 70)), 1), "sway": round(float(rng.uniform(-0.08, 0.08)), 3),
                "flower": _rosette_params(rng, small=True), "buds": bool(rng.random() < 0.5)}
    if fam == "keri":
        return {"family": "keri", "tip": [round(float(rng.uniform(0.68, 0.86)), 3), round(float(rng.uniform(0.04, 0.16)), 3)],
                "r": round(float(rng.uniform(0.22, 0.29)), 3), "fill": str(rng.choice(["rosette", "dots", "rings", "stripes"])),
                "pair": bool(rng.random() < 0.35), "inner": _rosette_params(rng, small=True)}
    if fam == "lotus":
        return {"family": "lotus", "petals": int(rng.choice([5, 7, 9])), "span": round(float(rng.uniform(120, 190)), 1),
                "layers": int(rng.integers(1, 3)), "shape": str(rng.choice(["lens", "teardrop", "spade"])),
                "cup": bool(rng.random() < 0.6), "dots": bool(rng.random() < 0.5)}
    return {"family": "geometric", "kind": str(rng.choice(["star", "nested", "chaupad", "chakra"])),
            "n": int(rng.choice([4, 5, 6, 8, 10, 12])), "inner": round(float(rng.uniform(0.35, 0.7)), 2),
            "rings": int(rng.integers(2, 4)), "spokes": int(rng.choice([8, 12, 16]))}


# ------------------------------------------------------------------ drawing
def _rot(pts, cx, cy, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def _petal(shape, r0, r1, w, n=36):
    """Petal along +x from r0 to r1 (unit coords around 0,0)."""
    if shape == "ellipse":
        cx, rx = (r0 + r1) / 2, (r1 - r0) / 2
        return [(cx + rx * math.cos(2 * math.pi * k / n), w * math.sin(2 * math.pi * k / n)) for k in range(n)]
    if shape == "round":
        rr = min(w * 1.3, (r1 - r0) / 2)
        cx = r1 - rr
        return [(cx + rr * math.cos(2 * math.pi * k / n), rr * math.sin(2 * math.pi * k / n)) for k in range(n)]
    ts = np.linspace(0, 1, n // 2)
    if shape == "lens":
        prof = np.sin(np.pi * ts)
    elif shape == "teardrop":
        prof = np.sin(np.pi * ts ** 0.6) * 1.1
    elif shape == "spade":
        prof = np.sin(np.pi * ts) * (1 + 0.5 * np.cos(np.pi * ts))
    else:  # heart: two lobes at the outer end
        prof = np.sin(np.pi * ts ** 0.8) ** 0.7
    top = [(r0 + (r1 - r0) * t, w * p) for t, p in zip(ts, prof)]
    bot = [(r0 + (r1 - r0) * t, -w * p) for t, p in zip(ts[::-1], prof[::-1])]
    return top + bot


def _poly(d, pts, S, cx, cy, ang, fill, scale=1.0):
    q = [(cx + S * scale * (x * math.cos(ang) - y * math.sin(ang)), cy + S * scale * (x * math.sin(ang) + y * math.cos(ang)))
         for x, y in pts]
    d.polygon(q, fill=fill)


def _circle(d, cx, cy, r, fill):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill)


def draw_rosette(d, p, S, cx, cy, scale=1.0):
    for ring in p["rings"]:
        n = ring["n"]
        for k in range(n):
            a = 2 * math.pi * (k + ring["off"]) / n - math.pi / 2
            pts = _petal(ring["shape"], ring["r0"], ring["r1"], ring["w"])
            _poly(d, pts, S, cx, cy, a, 255, scale)
            if ring["hole"] == "inner":
                pts2 = _petal(ring["shape"], ring["r0"] + (ring["r1"] - ring["r0"]) * 0.28,
                              ring["r1"] - (ring["r1"] - ring["r0"]) * 0.22, ring["w"] * 0.4)
                _poly(d, pts2, S, cx, cy, a, 0, scale)
            elif ring["hole"] == "vein":
                x0, x1 = ring["r0"] + 0.03, ring["r1"] - 0.05
                d.line([(cx + S * scale * x0 * math.cos(a), cy + S * scale * x0 * math.sin(a)),
                        (cx + S * scale * x1 * math.cos(a), cy + S * scale * x1 * math.sin(a))], fill=0,
                       width=max(1, int(S * scale * 0.018)))
            if ring["shape"] == "heart":
                tip = (ring["r1"] - 0.02)
                _circle(d, cx + S * scale * tip * math.cos(a), cy + S * scale * tip * math.sin(a), S * scale * ring["w"] * 0.32, 0)
    rc = p["rings"][-1]["r0"] * 0.9
    c = p.get("centre", "dot")
    _circle(d, cx, cy, S * scale * rc, 255)
    if c == "ring":
        _circle(d, cx, cy, S * scale * rc * 0.6, 0)
        _circle(d, cx, cy, S * scale * rc * 0.3, 255)
    elif c == "star":
        pts = []
        for k in range(10):
            r = rc * (0.75 if k % 2 == 0 else 0.35)
            pts.append((r * math.cos(k * math.pi / 5), r * math.sin(k * math.pi / 5)))
        _poly(d, pts, S, cx, cy, 0, 0, scale)
    elif c == "dots":
        for k in range(6):
            a = k * math.pi / 3
            _circle(d, cx + S * scale * rc * 0.55 * math.cos(a), cy + S * scale * rc * 0.55 * math.sin(a), S * scale * rc * 0.16, 0)
    else:
        _circle(d, cx, cy, S * scale * rc * 0.4, 0)
    if p.get("dots"):
        m = p["dots"]
        rr = p["rings"][0]["r1"] * 1.02
        if rr < 0.47:
            for k in range(m):
                a = 2 * math.pi * (k + 0.5) / m
                _circle(d, cx + S * scale * rr * math.cos(a), cy + S * scale * rr * math.sin(a), S * scale * 0.022, 255)


def _bez(p0, p1, p2, n=30):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in np.linspace(0, 1, n)]


def _keri_pts(tip, r, sc=1.0, cx=0.44, cy=0.64):
    c = lambda x, y: (cx + (x - cx) * sc, cy + (y - cy) * sc)  # noqa: E731
    pts = _bez(c(cx - r, cy), c(cx - r - 0.02, cy - 0.42), c(*tip))
    pts += _bez(c(*tip), c(tip[0] - 0.2, tip[1] + 0.12), c(cx + r * 0.72, cy - r * 0.7))
    for a in np.linspace(-math.pi / 4, math.pi, 50):
        pts.append(c(cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def draw_keri(d, p, S, ox=0, oy=0, flip=False, scale=1.0):
    def put(pts, fill):
        q = [(ox + S * scale * ((1 - x) if flip else x), oy + S * scale * y) for x, y in pts]
        d.polygon(q, fill=fill)
    tip, r = p["tip"], p["r"]
    put(_keri_pts(tip, r, 1.0), 255)
    put(_keri_pts(tip, r, 0.8), 0)
    cx = ox + S * scale * ((1 - 0.44) if flip else 0.44)
    cy = oy + S * scale * 0.64
    if p["fill"] == "rosette":
        put(_keri_pts(tip, r, 0.66), 255)
        _circle(d, cx, cy, S * scale * r * 0.62, 0)
        draw_rosette(d, p["inner"], S * r * 1.15, cx, cy, scale)
    elif p["fill"] == "dots":
        put(_keri_pts(tip, r, 0.64), 255)
        for k in range(8):
            a = k * math.pi / 4
            _circle(d, cx + S * scale * r * 0.42 * math.cos(a), cy + S * scale * r * 0.42 * math.sin(a), S * scale * 0.02, 0)
        _circle(d, cx, cy, S * scale * r * 0.16, 0)
    elif p["fill"] == "rings":
        for k, sc in enumerate([0.64, 0.48, 0.32]):
            put(_keri_pts(tip, r, sc), 255 if k % 2 == 0 else 0)
    else:  # stripes
        put(_keri_pts(tip, r, 0.66), 255)
        for k in range(-3, 4):
            x = cx + k * S * scale * 0.05
            d.line([(x - S * scale * 0.08, cy + S * scale * 0.14), (x + S * scale * 0.08, cy - S * scale * 0.14)], fill=0,
                   width=max(1, int(S * scale * 0.015)))


def draw_booti(d, p, S):
    sway = p["sway"]
    stem = _bez((0.5, 0.95), (0.5 + sway * 3, 0.65), (0.5, 0.34))
    d.line([(x * S, y * S) for x, y in stem], fill=255, width=max(2, int(S * 0.03)))
    for k in range(p["pairs"]):
        t = 0.25 + 0.55 * (k + 0.5) / p["pairs"]
        x, y = stem[int(t * (len(stem) - 1))]
        L = 0.2 * (1 - 0.15 * k)
        for side in (-1, 1):
            a = math.radians(-90 + side * p["angle"])
            pts = _petal(p["leaf"], 0.0, L, 0.06)
            _poly(d, pts, S, x * S, y * S, a, 255)
            _poly(d, [(0.03, 0), (L - 0.04, 0.004), (L - 0.04, -0.004)], S, x * S, y * S, a, 0)
    if p.get("buds"):
        for side in (-1, 1):
            a = math.radians(-90 + side * 28)
            bx, by = 0.5 * S + S * 0.2 * math.cos(a), 0.36 * S + S * 0.2 * math.sin(a)
            d.line([(0.5 * S, 0.38 * S), (bx, by)], fill=255, width=max(2, int(S * 0.02)))
            _circle(d, bx, by, S * 0.04, 255)
    draw_rosette(d, p["flower"], S * 0.52, 0.5 * S, 0.24 * S)


def draw_lotus(d, p, S):
    bx, by = 0.5 * S, 0.8 * S
    n, span = p["petals"], math.radians(p["span"])
    for layer in range(p["layers"]):
        L = 0.62 - 0.2 * layer
        for k in range(n - 2 * layer):
            m = n - 2 * layer
            a = -math.pi / 2 - span / 2 + span * (k / max(1, m - 1))
            _poly(d, _petal(p["shape"], 0.02, L, 0.1 - 0.02 * layer), S, bx, by, a, 255 if layer % 2 == 0 else 0)
            if layer == 0:
                _poly(d, _petal(p["shape"], 0.14, L - 0.12, 0.035), S, bx, by, a, 0)
    if p.get("cup"):
        d.chord([bx - 0.2 * S, by - 0.12 * S, bx + 0.2 * S, by + 0.12 * S], 0, 180, fill=255)
        d.chord([bx - 0.14 * S, by - 0.06 * S, bx + 0.14 * S, by + 0.07 * S], 0, 180, fill=0)
    if p.get("dots"):
        for k in range(5):
            a = -math.pi / 2 - span / 2 + span * k / 4
            _circle(d, bx + 0.72 * S * math.cos(a) * 0.62, by + 0.72 * S * math.sin(a) * 0.62 * 1.08, S * 0.025, 255)


def draw_geometric(d, p, S):
    c = S / 2
    if p["kind"] == "star":
        n = p["n"] if p["n"] >= 5 else 8
        for k, (ro, ri, f) in enumerate([(0.47, 0.47 * p["inner"], 255), (0.3, 0.3 * p["inner"], 0), (0.2, 0.2 * p["inner"], 255)]):
            pts = [(ro if j % 2 == 0 else ri, j * math.pi / n) for j in range(2 * n)]
            d.polygon([(c + S * r * math.cos(a - math.pi / 2), c + S * r * math.sin(a - math.pi / 2)) for r, a in pts], fill=f)
        _circle(d, c, c, S * 0.05, 0)
    elif p["kind"] == "nested":
        sides = p["n"] if p["n"] in (4, 6, 8) else 6
        for k in range(p["rings"] * 2):
            r = 0.47 * (1 - k / (p["rings"] * 2 + 0.6))
            d.polygon([(c + S * r * math.cos(2 * math.pi * j / sides + math.pi / sides * (k % 2)),
                        c + S * r * math.sin(2 * math.pi * j / sides + math.pi / sides * (k % 2))) for j in range(sides)],
                      fill=255 if k % 2 == 0 else 0)
    elif p["kind"] == "chaupad":
        a, b = 0.47, 0.15
        d.polygon([(c - b * S, c - a * S), (c + b * S, c - a * S), (c + b * S, c - b * S), (c + a * S, c - b * S),
                   (c + a * S, c + b * S), (c + b * S, c + b * S), (c + b * S, c + a * S), (c - b * S, c + a * S),
                   (c - b * S, c + b * S), (c - a * S, c + b * S), (c - a * S, c - b * S), (c - b * S, c - b * S)], fill=255)
        for dx, dy in [(0, -1), (1, 0), (0, 1), (-1, 0)]:
            x, y = c + dx * 0.31 * S, c + dy * 0.31 * S
            d.polygon([(x, y - 0.07 * S), (x + 0.07 * S, y), (x, y + 0.07 * S), (x - 0.07 * S, y)], fill=0)
        d.polygon([(c, c - 0.12 * S), (c + 0.12 * S, c), (c, c + 0.12 * S), (c - 0.12 * S, c)], fill=0)
        _circle(d, c, c, 0.05 * S, 255)
    else:  # chakra
        _circle(d, c, c, 0.46 * S, 255)
        _circle(d, c, c, 0.4 * S, 0)
        for k in range(p["spokes"]):
            a = 2 * math.pi * k / p["spokes"]
            d.line([(c + 0.12 * S * math.cos(a), c + 0.12 * S * math.sin(a)), (c + 0.4 * S * math.cos(a), c + 0.4 * S * math.sin(a))],
                   fill=255, width=max(2, int(S * 0.025)))
        _circle(d, c, c, 0.14 * S, 255)
        _circle(d, c, c, 0.07 * S, 0)


def make_mask(p, S):
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    f = p["family"]
    if f == "rosette":
        draw_rosette(d, p, S, S / 2, S / 2)
    elif f == "booti":
        draw_booti(d, p, S)
    elif f == "keri":
        if p.get("pair"):
            draw_keri(d, p, S, ox=-0.2 * S, oy=0.12 * S, scale=0.72)
            draw_keri(d, p, S, ox=0.48 * S, oy=0.12 * S, flip=True, scale=0.72)
        else:
            draw_keri(d, p, S)
    elif f == "lotus":
        draw_lotus(d, p, S)
    else:
        draw_geometric(d, p, S)
    return m


# ------------------------------------------------------------------ the day's theme
def signature(p):
    return hashlib.sha1(json.dumps(p, sort_keys=True).encode()).hexdigest()[:12]


def _coarse(p):
    """What a viewer would notice: family + main discrete choices. Two days may never share this for motif A."""
    f = p["family"]
    if f == "rosette":
        return f + ":" + "|".join(f'{r["n"]}{r["shape"]}{r["hole"]}' for r in p["rings"]) + p["centre"]
    if f == "booti":
        return f"{f}:{p['pairs']}{p['leaf']}{p['buds']}:" + _coarse(p["flower"])
    if f == "keri":
        return f"{f}:{p['fill']}{p['pair']}"
    if f == "lotus":
        return f"{f}:{p['petals']}{p['layers']}{p['shape']}{p['cup']}"
    return f"{f}:{p['kind']}{p['n']}{p.get('rings')}"


def load_used():
    try:
        return json.load(open(USED))
    except (OSError, ValueError):
        return {}


def theme_for(date, register=True, reroll=False):
    used = load_used()
    if reroll:
        used.pop(date, None)
    if date in used and not reroll:
        return used[date]["theme"]
    prev = [v for k, v in sorted(used.items()) if k < date]
    last = prev[-1]["theme"] if prev else None
    seen_a = {v["coarse_a"] for v in used.values()}
    seen_combo = {v["combo"] for v in used.values()}
    base = int(hashlib.sha1((date + (os.urandom(4).hex() if reroll else "")).encode()).hexdigest()[:8], 16)
    for attempt in range(500):
        rng = np.random.default_rng(base + attempt)
        fam_a = str(rng.choice([f for f in FAMILIES if not last or f != last["motifs"]["A"]["family"]]))
        th = {"motifs": {"A": gen_params(rng, fam_a),
                         "B": gen_params(rng, str(rng.choice([f for f in FAMILIES if f != fam_a and
                                                              (not last or f != last["motifs"]["B"]["family"])]))),
                         "C": gen_params(rng, small=True)},
              "layout": str(rng.choice([l for l in LAYOUTS if not last or l != last["layout"]])),
              "border": str(rng.choice([b for b in BORDERS if not last or b != last["border"]])),
              "paper": str(rng.choice([p for p in PAPERS if not last or p != last["paper"]])),
              "scale": round(float(rng.uniform(0.8, 1.2)), 2), "density": round(float(rng.uniform(0.85, 1.25)), 2)}
        ca = _coarse(th["motifs"]["A"])
        combo = ca + "/" + _coarse(th["motifs"]["B"]) + "/" + th["layout"] + "/" + th["border"] + "/" + th["paper"]
        if ca not in seen_a and combo not in seen_combo:
            break
    if register:
        used[date] = {"coarse_a": ca, "combo": combo, "sig": signature(th), "theme": th}
        os.makedirs(os.path.dirname(USED), exist_ok=True)
        with open(USED, "w") as f:
            json.dump(dict(sorted(used.items())), f, indent=1)
    return th


def describe(th):
    a, b = th["motifs"]["A"], th["motifs"]["B"]
    return (f"A={_coarse(a)}  B={_coarse(b)}  layout={th['layout']}  border={th['border']}  paper={th['paper']}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--reroll"]
    date = args[0]
    th = theme_for(date, reroll="--reroll" in sys.argv)
    print(date, describe(th))
    if len(args) > 1:
        sys.path.insert(0, os.path.dirname(__file__))
        import heritage
        heritage.set_theme(th)
        heritage.preview(args[1])
