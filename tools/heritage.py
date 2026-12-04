"""Heritage / traditional look for @naturaldye.sbpl (added 2 Dec 2026 at the user's request:
"daily same type ki post or reel ... thoda traditional krdo").

Hand-block-printed borders and fabrics (Bagru / Sanganer / Dabu feel), handmade-paper backgrounds, a Rajasthani
jharokha arch, a madder-red seal, and Hindi names in Devanagari next to the English. Everything is drawn in code
(no copied artwork). Colours should come from data/products.json `shade` hexes where a product is shown.

  python3 tools/heritage.py carousel SPEC.json OUT_DIR    -> OUT_DIR/01.jpg ... (1080x1350)
  python3 tools/heritage.py story    SPEC.json OUT.jpg    -> 1080x1920
  python3 tools/heritage.py reel     SPEC.json OUT.mp4    -> block-print stamping reel, 1080x1920, ~11-14 s

Common fields: "color" = main ink/dye hex, "seed" = int, "motif" = "A" | "B" | "C" (default: the day's generated motifs).
PATTERN OF THE DAY: put "date": "YYYY-MM-DD" at the top of every spec (carousel, story, reel). tools/patterns.py then
generates a NEW motif set, repeat layout (halfdrop/grid/diagonal/alternate/stripes/scatter/ogee/mirror), border style
(motifrow/mothda/scallop/dots/kangura) and paper colour for that date, never used on any earlier day, and logs it in
data/patterns_used.json. Don't hard-code motif names; the old fixed ones (buti, keri, jaal, chakri, bel) are fallbacks.
Hindi text: write real, correct Hindi in Devanagari (e.g. "हल्दी", "मजीठ", "नील", "लाख", "गेंदा", "अनार का छिलका").
Never put a Hindi word you are not sure of; leave "hindi" out instead.

CAROUSEL  {"slides": [ {slide}, ... ]}   (pick a different mix of types each day; never two identical types in a row)
  cover     {"kicker": "रंग कहानी · Rang Kahani", "hindi": "हल्दी", "title": "Apsara Yellow", "sub": "...", "color", "motif"}
            Printed fabric inside a jharokha arch, big Devanagari word, English title. A cover.
  ask       {"hindi": "कौन सा रंग?", "text": "Which part makes which colour?", "color", "motif"}
            Question cover: big question on paper inside a block-print border with a printed band.
  craft     {"name": "Dabu", "hindi": "दाबू", "place": "Bagru · Rajasthan", "body": "...", "color", "ground", "motif", "style": "dabu|bagru"}
            Full-bleed block-printed cloth with a hanging paper tag.
  fact      {"num": "01", "title": "...", "body": "...", "hindi": "जड़", "color", "motif"}
            Paper page, block-print border, motif divider, short fact. A printed strip shows the colour.
  swatches  {"title": "...", "items": [{"name", "hindi", "sub", "color", "motif"} x 2-6]}
            Hand-stamped swatch cards, like an old shade-card ledger.
  steps     {"title": "...", "hindi": "...", "steps": ["...", "..."] (3-4), "color", "motif"}
            Old recipe-card (nuskha) layout with motif bullets.
  quote     {"hindi": "...", "english": "...", "color", "motif"}   a line in Hindi + English inside a rosette frame
  end       {"line1": "...", "line2": "...", "cta": "DM us for samples", "color"}   paper, seal stamp, CTA

STORY  {"kicker", "hindi", "question", "line", "color", "motif"}   question / poll card in the same style

REEL  (style "blockprint"): a wooden block stamps motifs one by one across a cloth, row by row, one dye colour per row (pick a ground that contrasts: walnut brown #4a3222 or indigo #1f3468 for yellows/oranges, unbleached #efe3cc for reds/blues/browns),
      with a tiny label per colour; then a calm end card. Music: generated tanpura drone + pentatonic plucks + a soft
      thud on every stamp (original, no licensing).
  {"ground": "#4a3222", "text_hindi": "गेंदे से रंग", "text": "MARIGOLD TO YELLOW",
   "rows": [{"name": "Sun Yellow · marigold", "color": "#e8ec1f"}, ...] (3-5; "motif" optional, default the day's A/B),
   "cols": 4, "seed": 3, "end": {"line1", "line2", "cta"}}
"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FD = os.path.join(os.path.dirname(__file__), "fonts")
P = lambda f: os.path.join(FD, f)  # noqa: E731
ROZHA, TIRO, TIRO_I, LORA_I, LORA_B, POP, POP_SB = (P("RozhaOne-Regular.ttf"), P("TiroDevanagariHindi-Regular.ttf"),
                                                     P("TiroDevanagariHindi-Italic.ttf"), P("Lora-Italic.ttf"),
                                                     P("Lora-Bold.ttf"), P("Poppins-Regular.ttf"), P("Poppins-SemiBold.ttf"))
INK = (58, 34, 22)          # walnut-brown ink
MADDER = (152, 42, 34)      # madder / alizarin red
INDIGO = (31, 52, 98)
HALDI = (201, 146, 34)
PAPER = (240, 229, 206)
HANDLE = "@naturaldye.sbpl"
_f = {}


def font(p, s):
    if (p, s) not in _f:
        _f[(p, s)] = ImageFont.truetype(p, s, layout_engine=ImageFont.Layout.RAQM)
    return _f[(p, s)]


def rgb(h):
    if isinstance(h, tuple):
        return h
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def ink_for(c):
    """A printable darker ink of the same hue (natural dyes over-printed with iron/alum look)."""
    c = rgb(c)
    return mix(c, (40, 22, 14), 0.35) if lum(c) > 120 else c


def noise(rng, w, h, scale):
    small = rng.random((max(2, h // scale), max(2, w // scale)))
    return np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255


# ------------------------------------------------------------------ textures
def paper(w, h, seed, base=None):
    base = base or PAPER
    rng = np.random.default_rng(seed)
    a = np.ones((h, w, 3)) * np.array(base, float)
    a += (noise(rng, w, h, 120)[..., None] - 0.5) * 18
    a += (noise(rng, w, h, 6)[..., None] - 0.5) * 10
    fib = np.zeros((h, w))
    for _ in range(int(w * h / 9000)):               # paper fibres
        x, y = rng.integers(0, w), rng.integers(0, h)
        L, ang = rng.integers(6, 22), rng.random() * math.pi
        for k in range(L):
            xx, yy = int(x + k * math.cos(ang)), int(y + k * math.sin(ang))
            if 0 <= xx < w and 0 <= yy < h:
                fib[yy, xx] = 1
    a -= fib[..., None] * 22
    yy, xx = np.mgrid[0:h, 0:w]
    v = ((xx - w / 2) / w) ** 2 + ((yy - h / 2) / h) ** 2
    a *= (1 - 0.22 * v)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def cloth(w, h, color, seed):
    """Naturally dyed cotton: flat colour, weave, gentle dye mottling."""
    rng = np.random.default_rng(seed)
    c = np.array(mix(rgb(color), (150, 118, 84), 0.14), float)   # natural-dye softness, still reads as the shade
    a = np.ones((h, w, 3)) * c
    a *= (1 + (noise(rng, w, h, 90)[..., None] - 0.5) * 0.08)
    a *= (1 + (noise(rng, w, h, 14)[..., None] - 0.5) * 0.06)
    yy, xx = np.mgrid[0:h, 0:w]
    weave = (np.sin(xx * 1.9) * 0.5 + np.sin(yy * 2.1) * 0.5) * 4
    a += weave[..., None]
    a += (rng.random((h, w, 1)) - 0.5) * 8
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------ motifs (block faces), drawn as L masks
def _rot(pts, cx, cy, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def _ellipse(cx, cy, rx, ry, ang=0, n=40):
    pts = [(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]
    return _rot(pts, cx, cy, ang)


def m_buti(S):
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    c = S / 2
    for k in range(6):
        a = k * math.pi / 3
        px, py = c + 0.24 * S * math.cos(a), c + 0.24 * S * math.sin(a)
        d.polygon(_ellipse(px, py, 0.2 * S, 0.1 * S, a), fill=255)
        d.polygon(_ellipse(px, py, 0.1 * S, 0.035 * S, a), fill=0)
    d.ellipse([c - 0.1 * S, c - 0.1 * S, c + 0.1 * S, c + 0.1 * S], fill=255)
    d.ellipse([c - 0.045 * S, c - 0.045 * S, c + 0.045 * S, c + 0.045 * S], fill=0)
    return m


def _bez(p0, p1, p2, n=30):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in np.linspace(0, 1, n)]


def _keri_pts(S, sc=1.0, cx=0.44, cy=0.64, r=0.27):
    c = lambda x, y: (S * (cx + (x - cx) * sc), S * (cy + (y - cy) * sc))  # noqa: E731
    pts = _bez(c(cx - r, cy), c(cx - r - 0.02, cy - 0.42), c(0.8, 0.08))         # outer edge up to the curled tip
    pts += _bez(c(0.8, 0.08), c(0.6, 0.2), c(cx + r * 0.72, cy - r * 0.7))        # inner edge back to the body
    a0, a1 = -math.pi / 4, math.pi
    for a in np.linspace(a0, a1, 50):                                            # body round the bottom
        pts.append(c(cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def m_keri(S):
    """Paisley (keri / ambi) with an inner outline, a rosette and dots."""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    d.polygon(_keri_pts(S, 1.0), fill=255)
    d.polygon(_keri_pts(S, 0.78), fill=0)
    d.polygon(_keri_pts(S, 0.64), fill=255)
    cx, cy = 0.44 * S, 0.64 * S
    d.ellipse([cx - 0.07 * S, cy - 0.07 * S, cx + 0.07 * S, cy + 0.07 * S], fill=0)
    for k in range(6):
        a = k * math.pi / 3
        x, y = cx + 0.11 * S * math.cos(a), cy + 0.11 * S * math.sin(a)
        d.ellipse([x - 0.022 * S, y - 0.022 * S, x + 0.022 * S, y + 0.022 * S], fill=0)
    return m


def m_jaal(S):
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    c = S / 2
    d.polygon([(c, 0.06 * S), (0.94 * S, c), (c, 0.94 * S), (0.06 * S, c)], fill=255)
    d.polygon([(c, 0.18 * S), (0.82 * S, c), (c, 0.82 * S), (0.18 * S, c)], fill=0)
    d.polygon([(c, 0.3 * S), (0.7 * S, c), (c, 0.7 * S), (0.3 * S, c)], fill=255)
    d.ellipse([c - 0.06 * S, c - 0.06 * S, c + 0.06 * S, c + 0.06 * S], fill=0)
    for x, y in [(c, 0.02 * S), (0.98 * S, c), (c, 0.98 * S), (0.02 * S, c)]:
        d.ellipse([x - 0.04 * S, y - 0.04 * S, x + 0.04 * S, y + 0.04 * S], fill=255)
    return m


def m_chakri(S):
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    c = S / 2
    pts = []
    for k in range(16):
        r = 0.46 * S if k % 2 == 0 else 0.22 * S
        a = k * math.pi / 8
        pts.append((c + r * math.cos(a), c + r * math.sin(a)))
    d.polygon(pts, fill=255)
    d.ellipse([c - 0.16 * S, c - 0.16 * S, c + 0.16 * S, c + 0.16 * S], fill=0)
    d.ellipse([c - 0.09 * S, c - 0.09 * S, c + 0.09 * S, c + 0.09 * S], fill=255)
    return m


def m_bel(S):
    """Leaf-and-vine unit for borders."""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    d.line([(0, 0.5 * S), (S, 0.5 * S)], fill=255, width=max(2, int(0.05 * S)))
    for x0, up in [(0.28, 1), (0.72, -1)]:
        cx, cy = x0 * S, 0.5 * S - up * 0.2 * S
        d.polygon(_ellipse(cx, cy, 0.2 * S, 0.085 * S, -up * 0.6), fill=255)
        d.line([(cx - 0.12 * S, cy + up * 0.07 * S), (cx + 0.12 * S, cy - up * 0.07 * S)], fill=0, width=2)
    d.ellipse([0.46 * S, 0.42 * S, 0.54 * S, 0.58 * S], fill=255)
    return m


MOTIFS = {"buti": m_buti, "keri": m_keri, "jaal": m_jaal, "chakri": m_chakri, "bel": m_bel}

# ------------------------------------------------------------------ pattern of the day (tools/patterns.py)
import patterns  # noqa: E402

THEME = None          # set_theme(): {"motifs": {"A","B","C"}, "layout", "border", "paper", "scale", "density"}
_mask_cache = {}


def set_theme(th):
    global THEME, PAPER
    THEME = th
    _mask_cache.clear()
    if th:
        PAPER = patterns.PAPERS.get(th.get("paper"), PAPER)


def motif_mask(motif, S):
    """"A"/"B"/"C" = the day's generated motifs (main / second / small filler); a name = a classic fixed motif."""
    key = (motif, S)
    if key not in _mask_cache:
        if THEME and motif in THEME["motifs"]:
            _mask_cache[key] = patterns.make_mask(THEME["motifs"][motif], S)
        else:
            _mask_cache[key] = MOTIFS.get(motif, m_buti)(S)
    return _mask_cache[key]


def stamp(canvas, motif, S, x, y, color, rng, ang=0.0, alpha=0.92, flip=False):
    """Hand-block impression: uneven ink, small gaps, slight blur at the edges."""
    S = int(S)
    m = motif_mask(motif, S)
    if flip:
        m = m.transpose(Image.FLIP_TOP_BOTTOM)
    if ang:
        m = m.rotate(math.degrees(ang), resample=Image.BICUBIC)
    a = np.asarray(m, float) / 255
    dens = 0.72 + 0.28 * noise(rng, S, S, max(3, S // 6))
    gaps = (noise(rng, S, S, max(2, S // 18)) > 0.86) * 0.55
    a = np.clip(a * dens * (1 - gaps) * alpha, 0, 1)
    al = Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    lay = Image.new("RGBA", (S, S), (*rgb(color), 0))
    lay.putalpha(al)
    canvas.alpha_composite(lay, (int(x - S / 2), int(y - S / 2)))


def printed(w, h, ground, ink, motif, seed, S=130, style="bagru", density=1.0, layout=None):
    """Block-printed fabric in the day's repeat layout, jittered like hand printing. style dabu = pale resist motifs."""
    rng = np.random.default_rng(seed)
    base = cloth(w, h, ground, seed).convert("RGBA")
    col = mix(rgb(ground), (246, 238, 222), 0.72) if style == "dabu" else rgb(ink)
    col2 = mix(col, rgb(ground), 0.35)
    lay = layout or (THEME or {}).get("layout", "halfdrop")
    if THEME:
        S = int(S * THEME.get("scale", 1))
        density *= THEME.get("density", 1)
    filler = "C" if THEME else "chakri"
    step = int(S * 1.25 / density)
    J = lambda: rng.normal(0, 3)  # noqa: E731
    R = lambda: rng.normal(0, 0.03)  # noqa: E731
    if lay == "ogee":
        d = ImageDraw.Draw(base)
        for x0 in range(-step, w + step, step):
            for sgn in (-1, 1):
                pts = [(x0 + sgn * step / 2 * math.sin(math.pi * yy / step), yy) for yy in range(-step, h + step, 6)]
                d.line(pts, fill=(*col, 200), width=max(2, S // 28))
        for j, y in enumerate(range(-step // 2, h + step, step)):
            for x in range(-step // 2, w + step, step):
                stamp(base, motif, int(S * 0.62), x + J(), y + step / 2 + J(), col, rng, R())
        return base
    if lay == "scatter":
        n = int(w * h / (step * step) * 1.7)
        pts = []
        for _ in range(n * 30):
            if len(pts) >= n:
                break
            x, y = rng.uniform(-S / 3, w + S / 3), rng.uniform(-S / 3, h + S / 3)
            if all((x - a) ** 2 + (y - b) ** 2 > (step * 0.62) ** 2 for a, b in pts):
                pts.append((x, y))
        for x, y in pts:
            stamp(base, motif, int(S * rng.uniform(0.75, 1.0)), x, y, col, rng, rng.uniform(-0.6, 0.6))
        return base
    if lay == "stripes":
        band = int(S * 0.42)
        y = -step // 3
        j = 0
        d = ImageDraw.Draw(base)
        while y < h + step:
            for x in range(-step // 2 + (step // 2 if j % 2 else 0), w + step, step):
                stamp(base, motif, S, x + J(), y + J(), col, rng, R())
            yb = y + step / 2 + band / 2 - 4
            d.line([(0, yb - band / 2), (w, yb - band / 2)], fill=(*col2, 220), width=2)
            d.line([(0, yb + band / 2), (w, yb + band / 2)], fill=(*col2, 220), width=2)
            for x in range(0, w + band, int(band * 1.15)):
                stamp(base, filler, int(band * 0.8), x + J(), yb, col2, rng)
            y += step + band
            j += 1
        return base
    for j, y in enumerate(range(-step // 2, h + step, step)):
        for i, x in enumerate(range(-step // 2, w + step, step)):
            if lay == "halfdrop" or lay == "alternate" or lay == "mirror":
                xx = x + (step // 2 if j % 2 else 0)
            elif lay == "diagonal":
                xx = x + (j * step // 3) % step
            else:  # grid
                xx = x
            if lay == "alternate" and (i + j) % 2:
                stamp(base, filler, int(S * 0.55), xx + J(), y + J(), col2, rng, R())
            else:
                stamp(base, motif, S, xx + J(), y + J(), col, rng, R(), flip=(lay == "mirror" and j % 2 == 1))
    return base


def border(canvas, motif, color, seed, S=64, inset=26, color2=None, style=None):
    """Frame in the day's border style. Always fills the band inset .. inset+S+14 (layouts rely on that)."""
    rng = np.random.default_rng(seed)
    w, h = canvas.size
    d = ImageDraw.Draw(canvas)
    c = rgb(color)
    c2 = rgb(color2) if color2 else c
    st = style or (THEME or {}).get("border", "motifrow")
    if THEME and motif in MOTIFS:
        motif = "C"
    o1, o2 = inset, inset + S + 14
    for off, wd in [(o1, 3), (o2, 2)]:
        d.rectangle([off, off, w - off, h - off], outline=(*c, 230), width=wd)
    mid = inset + 7 + S / 2
    if st == "motifrow":
        n = max(4, int((w - 2 * mid) / (S * 1.05)))
        for k in range(n + 1):
            x = mid + k * (w - 2 * mid) / n
            for y in (mid, h - mid):
                stamp(canvas, motif, S, x, y, c if k % 2 == 0 else c2, rng)
        n = max(4, int((h - 2 * mid) / (S * 1.05)))
        for k in range(1, n):
            y = mid + k * (h - 2 * mid) / n
            for x in (mid, w - mid):
                stamp(canvas, motif, S, x, y, c if k % 2 == 0 else c2, rng)
        return
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    a0, a1 = o1 + 8, o2 - 8          # band
    bw = a1 - a0

    def edges(fn, step):
        for x in np.arange(a0, w - a0 - step + 1, step):            # top / bottom
            fn(x, a0, step, "h", 1)
            fn(x, h - a1, step, "h", -1)
        for y in np.arange(a1, h - a1 - step + 1, step):            # left / right
            fn(a0, y, step, "v", 1)
            fn(w - a1, y, step, "v", -1)

    if st == "mothda":
        k = [0]

        def tri(x, y, s, o, sg):
            col = c if k[0] % 2 == 0 else c2
            k[0] += 1
            if o == "h":
                ld.polygon([(x, y + bw), (x + s / 2, y), (x + s, y + bw)], fill=(*col, 230))
            else:
                ld.polygon([(x + bw, y), (x, y + s / 2), (x + bw, y + s)], fill=(*col, 230))
        edges(tri, bw * 0.9)
    elif st == "scallop":
        def sc(x, y, s, o, sg):
            if o == "h":
                ld.pieslice([x, y - s / 2 + (bw / 2 if sg > 0 else bw / 2), x + s, y + s / 2 + bw / 2], 0 if sg > 0 else 180,
                            180 if sg > 0 else 360, fill=(*c, 220))
                ld.ellipse([x + s / 2 - 5, y + bw / 2 - 5, x + s / 2 + 5, y + bw / 2 + 5], fill=(*c2, 255))
            else:
                ld.pieslice([x + bw / 2 - s / 2, y, x + bw / 2 + s / 2, y + s], -90 if sg > 0 else 90, 90 if sg > 0 else 270,
                            fill=(*c, 220))
                ld.ellipse([x + bw / 2 - 5, y + s / 2 - 5, x + bw / 2 + 5, y + s / 2 + 5], fill=(*c2, 255))
        edges(sc, bw * 0.95)
    elif st == "kangura":
        def kg(x, y, s, o, sg):
            q = s / 4
            if o == "h":
                yb = y + bw if sg > 0 else y
                yt = y + bw * 0.25 if sg > 0 else y + bw * 0.75
                ym = (yb + yt) / 2
                ld.polygon([(x, yb), (x, ym), (x + q, ym), (x + q, yt), (x + 3 * q, yt), (x + 3 * q, ym), (x + s, ym), (x + s, yb)],
                           fill=(*c, 225))
            else:
                xb = x + bw if sg > 0 else x
                xt = x + bw * 0.25 if sg > 0 else x + bw * 0.75
                xm = (xb + xt) / 2
                ld.polygon([(xb, y), (xm, y), (xm, y + q), (xt, y + q), (xt, y + 3 * q), (xm, y + 3 * q), (xm, y + s), (xb, y + s)],
                           fill=(*c, 225))
        edges(kg, bw * 1.3)
    else:  # dots: a row of dots between rules, small stamp in each corner
        def dt(x, y, s, o, sg):
            cx, cy = (x + s / 2, y + bw / 2) if o == "h" else (x + bw / 2, y + s / 2)
            r = bw * 0.16
            ld.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*(c if int(x + y) % 2 else c2), 235))
        edges(dt, bw * 0.55)
    canvas.alpha_composite(lay)
    for x, y in [(mid, mid), (w - mid, mid), (mid, h - mid), (w - mid, h - mid)]:
        ImageDraw.Draw(canvas).rectangle([x - S / 2 - 4, y - S / 2 - 4, x + S / 2 + 4, y + S / 2 + 4], fill=(*PAPER, 255))
        stamp(canvas, motif, S, x, y, c, rng)


def divider(canvas, cx, y, color, seed, width=360):
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(canvas)
    c = rgb(color)
    d.line([(cx - width / 2, y), (cx - 34, y)], fill=c, width=2)
    d.line([(cx + 34, y), (cx + width / 2, y)], fill=c, width=2)
    for s in (-1, 1):
        d.ellipse([cx + s * (width / 2 + 6) - 5, y - 5, cx + s * (width / 2 + 6) + 5, y + 5], fill=c)
    stamp(canvas, "C" if THEME else "chakri", 50, cx, y, c, rng)


def arch_mask(w, h, x0, x1, y_top, y_bot):
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    ys = y_top + (x1 - x0) * 0.42
    pts = [(x0, y_bot), (x0, ys)]
    for u in np.linspace(0, 1, 80):
        x = x0 + (x1 - x0) * u
        k = abs(u - 0.5) * 2
        y = ys - (ys - y_top) * (1 - k ** 1.6) ** 0.7
        pts.append((x, y))
    pts += [(x1, ys), (x1, y_bot)]
    d.polygon(pts, fill=255)
    return m, pts


def seal(canvas, cx, cy, r, color=MADDER, seed=1):
    """Round chop/seal: SODHANI BIOTECH · JAIPUR around a buti."""
    rng = np.random.default_rng(seed)
    S = int(r * 2 + 8)
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c = S / 2
    d.ellipse([4, 4, S - 4, S - 4], outline=(*color, 255), width=max(3, int(r * 0.06)))
    d.ellipse([c - r * 0.62, c - r * 0.62, c + r * 0.62, c + r * 0.62], outline=(*color, 255), width=2)
    txt = "SODHANI BIOTECH  ·  JAIPUR  ·  "
    f = font(POP_SB, max(12, int(r * 0.16)))
    for i, ch in enumerate(txt):
        a = -math.pi / 2 + 2 * math.pi * i / len(txt)
        g = Image.new("RGBA", (int(r * 0.3), int(r * 0.3)), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((g.size[0] / 2, g.size[1] / 2), ch, font=f, fill=(*color, 255), anchor="mm")
        g = g.rotate(-math.degrees(a) - 90, resample=Image.BICUBIC)
        lay.alpha_composite(g, (int(c + r * 0.8 * math.cos(a) - g.size[0] / 2), int(c + r * 0.8 * math.sin(a) - g.size[1] / 2)))
    stamp(lay, "A" if THEME else "buti", int(r * 1.0), c, c, color, rng)
    a = np.asarray(lay.getchannel("A"), float) * (0.75 + 0.25 * noise(rng, S, S, 9))
    lay.putalpha(Image.fromarray(a.astype(np.uint8)))
    canvas.alpha_composite(lay.rotate(-8, resample=Image.BICUBIC), (int(cx - S / 2), int(cy - S / 2)))


# ------------------------------------------------------------------ text helpers
def wrap(d, text, f, maxw):
    out, line = [], ""
    for w_ in text.split():
        t = (line + " " + w_).strip()
        if d.textlength(t, font=f) <= maxw or not line:
            line = t
        else:
            out.append(line)
            line = w_
    if line:
        out.append(line)
    return out


def fit(d, text, path, start, maxw, mn=28):
    s = start
    while s > mn and d.textlength(text, font=font(path, s)) > maxw:
        s -= 2
    return font(path, s)


def ctext(d, y, text, f, fill, W):
    text = text.replace("→", "·").replace("->", "·")
    d.text((W / 2, y), text, font=f, fill=fill, anchor="ma")


def block(d, y, text, f, fill, W, maxw, lh):
    for ln in wrap(d, text, f, maxw):
        ctext(d, y, ln, f, fill, W)
        y += lh
    return y


def foot(d, i, n, W, H, col=INK, inset=0):
    f = font(POP, 24)
    d.text((70 + inset, H - 66 - inset), f"{i} / {n}", font=f, fill=col)
    d.text((W - 70 - inset, H - 66 - inset), HANDLE, font=f, fill=col, anchor="ra")


# ------------------------------------------------------------------ carousel slides (1080x1350)
W, H = 1080, 1350


def c_cover(s, i, n, seed):
    col = rgb(s.get("color", "#a8322d"))
    im = paper(W, H, seed).convert("RGBA")
    m, pts = arch_mask(W, H, 150, W - 150, 120, 800)
    fab = printed(W, H, s.get("ground", col), ink_for(s.get("ink", col)), s.get("motif", "A"), seed,
                  S=110, style=s.get("style", "dabu" if lum(col) < 110 else "bagru"))
    im.paste(fab, (0, 0), m)
    d = ImageDraw.Draw(im)
    d.line(pts + [pts[0]], fill=(*HALDI, 255), width=6)
    off = [(x + (-14 if x < W / 2 else 14 if x > W / 2 else 0), y - 14) for x, y in pts[1:-1]]
    d.line(off, fill=(*INK, 255), width=2)
    border(im, "C", INK, seed + 1, S=46, inset=22)
    d = ImageDraw.Draw(im)
    y = 840
    if s.get("kicker"):
        ctext(d, y, s["kicker"], font(TIRO, 34), MADDER, W)
        y += 60
    if s.get("hindi"):
        f = fit(d, s["hindi"], TIRO, 150 if not s.get("sub") else 92, W - 220)  # smaller with a sub-line, keeps the footer clear
        ctext(d, y - 10, s["hindi"], f, INK, W)
        y += int(f.size * 1.35)
    f = fit(d, s.get("title", ""), ROZHA, 92, W - 220)
    ctext(d, y, s.get("title", ""), f, col if lum(col) < 150 else INK, W)
    y += int(f.size * 1.2)
    if s.get("sub"):
        block(d, y, s["sub"], font(LORA_I, 34), INK, W, W - 260, 44)
    foot(d, i, n, W, H, inset=90)
    return im


def c_ask(s, i, n, seed):
    col = rgb(s.get("color", "#1f3468"))
    im = paper(W, H, seed).convert("RGBA")
    band = printed(W - 260, 300, s.get("ground", col), ink_for(col), s.get("motif", "A"), seed, S=90,
                   style="dabu" if lum(col) < 110 else "bagru")
    mk = Image.new("L", band.size, 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, band.size[0] - 1, band.size[1] - 1], 22, fill=255)
    im.paste(band, (130, H - 300 - 200), mk)
    border(im, s.get("border_motif", "C"), MADDER, seed + 2, S=50, inset=22, color2=INDIGO)
    d = ImageDraw.Draw(im)
    y = 210
    if s.get("hindi"):
        f = fit(d, s["hindi"], TIRO, 120, W - 240)
        ctext(d, y, s["hindi"], f, MADDER, W)
        y += int(f.size * 1.45)
    divider(im, W / 2, y + 10, HALDI, seed)
    d = ImageDraw.Draw(im)
    y += 60
    f = font(ROZHA, 76)
    lines = wrap(d, s.get("text", ""), f, W - 260)
    while len(lines) > 4 and f.size > 50:
        f = font(ROZHA, f.size - 6)
        lines = wrap(d, s.get("text", ""), f, W - 260)
    for ln in lines:
        ctext(d, y, ln, f, INK, W)
        y += int(f.size * 1.15)
    if s.get("swipe", True):
        ctext(d, H - 580, s.get("swipe_text", "Swipe to find out  »"), font(LORA_I, 34), INK, W)
    foot(d, i, n, W, H, inset=90)
    return im


def c_craft(s, i, n, seed):
    col = rgb(s.get("color", "#1f3468"))
    ground = s.get("ground", col)
    im = printed(W, H, ground, ink_for(s.get("ink", col)), s.get("motif", "A"), seed, S=150,
                 style=s.get("style", "dabu"))
    d = ImageDraw.Draw(im)
    tx0, ty0, tx1, ty1 = 140, 760, W - 140, 1210
    d.line([(W / 2, 600), (W / 2 - 60, ty0), (W / 2 + 60, ty0)], fill=(*INK, 255), width=3)
    tag = paper(tx1 - tx0, ty1 - ty0, seed + 5).convert("RGBA")
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([tx0 + 10, ty0 + 14, tx1 + 10, ty1 + 14], 18, fill=(0, 0, 0, 90))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    mk = Image.new("L", tag.size, 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, tag.size[0] - 1, tag.size[1] - 1], 18, fill=255)
    im.paste(tag, (tx0, ty0), mk)
    d = ImageDraw.Draw(im)
    d.ellipse([W / 2 - 12, ty0 + 20, W / 2 + 12, ty0 + 44], outline=INK, width=3)
    y = ty0 + 66
    name = s.get("name", "")
    if s.get("hindi"):
        name = f"{name} · {s['hindi']}"
    f = fit(d, name, TIRO, 78, tx1 - tx0 - 60)
    ctext(d, y, name, f, INK, W)
    y += int(f.size * 1.3)
    if s.get("place"):
        ctext(d, y, s["place"], font(LORA_I, 32), MADDER, W)
        y += 54
    if s.get("body"):
        block(d, y, s["body"], font(POP, 30), INK, W, tx1 - tx0 - 80, 42)
    light = lum(rgb(ground)) > 140
    foot(d, i, n, W, H, INK if light else (246, 238, 222))
    return im


def c_fact(s, i, n, seed):
    col = rgb(s.get("color", "#a8322d"))
    im = paper(W, H, seed).convert("RGBA")
    border(im, s.get("border_motif", "C"), INK, seed + 3, S=44, inset=22)
    strip = printed(W - 260, 400, col, ink_for(col), s.get("motif", "A"), seed, S=96,
                    style="dabu" if lum(col) < 110 else "bagru")
    mk = Image.new("L", strip.size, 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, strip.size[0] - 1, strip.size[1] - 1], 22, fill=255)
    im.paste(strip, (130, 150), mk)
    d = ImageDraw.Draw(im)
    if s.get("hindi"):
        f = fit(d, s["hindi"], TIRO, 110, W - 360)
        tw = d.textlength(s["hindi"], font=f) + 70
        d.rounded_rectangle([W / 2 - tw / 2, 480, W / 2 + tw / 2, 500 + f.size * 1.25], 16, fill=(*PAPER, 240))
        ctext(d, 492, s["hindi"], f, INK, W)
    y = 680
    if s.get("num"):
        ctext(d, y, s["num"], font(ROZHA, 56), MADDER, W)
        y += 80
    f = fit(d, s.get("title", ""), ROZHA, 74, W - 260)
    ctext(d, y, s.get("title", ""), f, INK, W)
    y += int(f.size * 1.3)
    divider(im, W / 2, y + 8, HALDI, seed)
    d = ImageDraw.Draw(im)
    block(d, y + 60, s.get("body", ""), font(LORA_I, 42), INK, W, W - 300, 58)
    foot(d, i, n, W, H, inset=90)
    return im


def c_swatches(s, i, n, seed):
    im = paper(W, H, seed, base=mix(PAPER, (200, 170, 130), 0.12)).convert("RGBA")
    d = ImageDraw.Draw(im)
    ctext(d, 110, s.get("title", ""), fit(d, s.get("title", ""), ROZHA, 70, W - 200), INK, W)
    if s.get("hindi"):
        ctext(d, 200, s["hindi"], font(TIRO, 46), MADDER, W)
    items = s.get("items", [])[:6]
    cols = 2 if len(items) <= 4 else 3
    rows = math.ceil(len(items) / cols)
    gx, top = 50, 300
    cw = (W - 120 - gx * (cols - 1)) / cols
    ch = (H - top - 130 - 40 * (rows - 1)) / rows
    for k, it in enumerate(items):
        r, c = divmod(k, cols)
        x0, y0 = 60 + c * (cw + gx), top + r * (ch + 40)
        sw_h = ch - 120
        c_ = rgb(it["color"])
        sw = printed(int(cw), int(sw_h), c_, ink_for(c_), it.get("motif", ["A", "B", "A", "B", "A", "B"][k]),
                     seed + k * 7, S=70, style="dabu" if lum(c_) < 110 else "bagru")
        ImageDraw.Draw(im).rectangle([x0 + 6, y0 + 8, x0 + cw + 6, y0 + sw_h + 8], fill=(0, 0, 0, 40))
        im.paste(sw, (int(x0), int(y0)))
        d = ImageDraw.Draw(im)
        nm = it.get("name", "")
        d.text((x0 + cw / 2, y0 + sw_h + 14), nm, font=fit(d, nm, LORA_B, 32, cw), fill=INK, anchor="ma")
        sub = " · ".join(t for t in [it.get("hindi"), it.get("sub")] if t)
        if sub:
            d.text((x0 + cw / 2, y0 + sw_h + 60), sub, font=fit(d, sub, TIRO_I, 30, cw), fill=MADDER, anchor="ma")
    foot(d, i, n, W, H)
    return im


def c_steps(s, i, n, seed):
    col = rgb(s.get("color", "#a8322d"))
    im = paper(W, H, seed, base=mix(PAPER, (200, 170, 130), 0.06)).convert("RGBA")
    border(im, "C", col, seed + 4, S=48, inset=22, color2=INK)
    d = ImageDraw.Draw(im)
    y = 170
    if s.get("hindi"):
        ctext(d, y, s["hindi"], font(TIRO, 54), MADDER, W)
        y += 84
    f = fit(d, s.get("title", ""), ROZHA, 70, W - 240)
    ctext(d, y, s.get("title", ""), f, INK, W)
    y += int(f.size * 1.3)
    divider(im, W / 2, y + 6, HALDI, seed)
    y += 70
    rng = np.random.default_rng(seed)
    steps = s.get("steps", [])[:4]
    for k, st in enumerate(steps):
        stamp(im, s.get("motif", "C"), 58, 200, y + 30, col, rng)
        d = ImageDraw.Draw(im)
        d.text((200, y + 30), str(k + 1), font=font(ROZHA, 30), fill=PAPER, anchor="mm")
        lines = wrap(d, st, font(POP, 34), W - 420)
        for j, ln in enumerate(lines):
            d.text((260, y + j * 46), ln, font=font(POP, 34), fill=INK)
        y += max(1, len(lines)) * 46 + 52
    foot(d, i, n, W, H, inset=90)
    return im


def c_quote(s, i, n, seed):
    col = rgb(s.get("color", "#1f3468"))
    im = printed(W, H, col, ink_for(col), s.get("motif", "A"), seed, S=120, style="dabu" if lum(col) < 110 else "bagru")
    d = ImageDraw.Draw(im)
    R = 400
    pap = paper(2 * R, 2 * R, seed + 9).convert("RGBA")
    mk = Image.new("L", pap.size, 0)
    ImageDraw.Draw(mk).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
    im.paste(pap, (W // 2 - R, H // 2 - R - 20), mk)
    d = ImageDraw.Draw(im)
    d.ellipse([W / 2 - R + 18, H / 2 - R - 2, W / 2 + R - 18, H / 2 + R - 38], outline=HALDI, width=4)
    y = H / 2 - 200
    if s.get("hindi"):
        y = block(d, y, s["hindi"], font(TIRO, 58), MADDER, W, 2 * R - 180, 78) + 20
    divider(im, W / 2, y + 10, INK, seed, width=260)
    d = ImageDraw.Draw(im)
    block(d, y + 60, s.get("english", ""), font(LORA_I, 40), INK, W, 2 * R - 200, 54)
    foot(d, i, n, W, H, (246, 238, 222) if lum(col) < 140 else INK)
    return im


def c_end(s, i, n, seed):
    col = rgb(s.get("color", "#a8322d"))
    im = paper(W, H, seed).convert("RGBA")
    band = printed(W, 170, col, ink_for(col), "B", seed, S=80, style="dabu" if lum(col) < 110 else "bagru")
    im.paste(band, (0, 0))
    im.paste(band.transpose(Image.FLIP_TOP_BOTTOM), (0, H - 170))
    seal(im, W / 2, 420, 150, MADDER, seed)
    d = ImageDraw.Draw(im)
    ctext(d, 640, s.get("line1", ""), fit(d, s.get("line1", ""), ROZHA, 76, W - 200), INK, W)
    ctext(d, 740, s.get("line2", ""), fit(d, s.get("line2", ""), LORA_I, 60, W - 200), MADDER, W)
    divider(im, W / 2, 860, HALDI, seed)
    d = ImageDraw.Draw(im)
    ctext(d, 910, "Sodhani Biotech", font(POP_SB, 46), INK, W)
    ctext(d, 975, "Natural dyes & dye extracts · Jaipur", font(POP, 30), (110, 90, 70), W)
    cta = s.get("cta", "DM us for samples")
    f = font(POP_SB, 38)
    tw = d.textlength(cta, font=f) + 80
    d.rounded_rectangle([W / 2 - tw / 2, 1050, W / 2 + tw / 2, 1124], 37, fill=INK)
    ctext(d, 1066, cta, f, PAPER, W)
    return im


SLIDES = {"cover": c_cover, "ask": c_ask, "craft": c_craft, "fact": c_fact, "swatches": c_swatches,
          "steps": c_steps, "quote": c_quote, "end": c_end}


def carousel(spec, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    sl = spec["slides"]
    base = spec.get("seed", 11)
    for k, s in enumerate(sl, 1):
        im = SLIDES[s["type"]](s, k, len(sl), base + k * 13).convert("RGB")
        p = os.path.join(out_dir, f"{k:02d}.jpg")
        im.save(p, "JPEG", quality=90)
        print(p)


# ------------------------------------------------------------------ story (1080x1920)
def story(s, out):
    SW, SH = 1080, 1920
    col = rgb(s.get("color", "#a8322d"))
    seed = s.get("seed", 5)
    im = paper(SW, SH, seed).convert("RGBA")
    m, pts = arch_mask(SW, SH, 140, SW - 140, 150, 980)
    fab = printed(SW, SH, col, ink_for(col), s.get("motif", "A"), seed, S=120,
                  style="dabu" if lum(col) < 110 else "bagru")
    im.paste(fab, (0, 0), m)
    d = ImageDraw.Draw(im)
    d.line(pts + [pts[0]], fill=(*HALDI, 255), width=6)
    border(im, "C", INK, seed + 1, S=50, inset=24)
    d = ImageDraw.Draw(im)
    y = 1030
    if s.get("kicker"):
        ctext(d, y, s["kicker"], font(POP_SB, 34), MADDER, SW)
        y += 70
    if s.get("hindi"):
        f = fit(d, s["hindi"], TIRO, 110, SW - 240)
        ctext(d, y, s["hindi"], f, INK, SW)
        y += int(f.size * 1.4)
    y = block(d, y, s.get("question", ""), font(ROZHA, 72), INK, SW, SW - 260, 86) + 20
    divider(im, SW / 2, y + 10, HALDI, seed)
    d = ImageDraw.Draw(im)
    block(d, y + 60, s.get("line", ""), font(LORA_I, 38), INK, SW, SW - 280, 52)
    ctext(d, SH - 150, "SODHANI BIOTECH · JAIPUR  |  " + HANDLE, font(POP, 26), (110, 90, 70), SW)
    im.convert("RGB").save(out, "JPEG", quality=90)
    print(out)


# ------------------------------------------------------------------ reel: block printing
RW, RH, FPS = 1080, 1920, 30


def raga_music(path, seconds, stamp_times, seed=0):
    """Tanpura-like drone (Sa-Pa-Sa) + Bhupali-pentatonic plucks + a soft wooden thud per stamp. Original."""
    sr = 44100
    n = int(sr * seconds)
    t = np.arange(n) / sr
    rng = np.random.default_rng(seed)
    sa = 138.6                                   # C#3
    out = np.zeros(n)
    for k, ratio in enumerate([1.5 / 2, 1, 1, 0.5]):   # Pa(low) Sa Sa Sa(low), plucked every 0.6 s in a cycle
        f = sa * ratio
        for s0 in np.arange(k * 0.6, seconds, 2.4):
            i0 = int(s0 * sr)
            L = min(n - i0, int(3.2 * sr))
            if L <= 0:
                continue
            tt = np.arange(L) / sr
            env = np.exp(-tt * 0.9) * np.minimum(1, tt / 0.03)
            sig = sum(np.sin(2 * np.pi * f * h * tt + 0.3 * np.sin(2 * np.pi * 0.5 * tt)) / h ** 1.2 for h in range(1, 7))
            out[i0:i0 + L] += 0.05 * env * sig
    scale = [0, 2, 4, 7, 9, 12, 14, 16]          # Sa Re Ga Pa Dha (Bhupali)
    for s0 in np.arange(0.4, seconds - 1.2, 0.6):
        if rng.random() < 0.3:
            continue
        i0 = int(s0 * sr)
        L = min(n - i0, int(1.2 * sr))
        tt = np.arange(L) / sr
        f = sa * 2 * 2 ** (scale[rng.integers(0, len(scale))] / 12)
        env = np.exp(-tt * 4.5) * np.minimum(1, tt / 0.005)
        out[i0:i0 + L] += 0.07 * env * (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * 2 * f * tt) + 0.15 * np.sin(2 * np.pi * 3 * f * tt))
    for st in stamp_times:                        # wooden block thud
        i0 = int(st * sr)
        L = min(n - i0, int(0.18 * sr))
        if L <= 0:
            continue
        tt = np.arange(L) / sr
        f = 95 * np.exp(-tt * 18) + 70
        out[i0:i0 + L] += 0.22 * np.exp(-tt * 28) * np.sin(2 * np.pi * np.cumsum(f) / sr)
        out[i0:i0 + L] += 0.03 * np.exp(-tt * 60) * rng.standard_normal(L)
    fade = np.clip(np.minimum(t / 0.4, (seconds - t) / 1.2), 0, 1)
    out = out * fade
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.7
    st = np.stack([out, np.roll(out, 220)], axis=1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def wood_block(S):
    """Top-down-ish carved wooden block with a handle knob, plus soft shadow."""
    pad = 40
    im = Image.new("RGBA", (S + 2 * pad, S + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad + 14, pad + 22, pad + S + 14, pad + S + 22], 16, fill=(0, 0, 0, 110))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    rng = np.random.default_rng(3)
    a = np.ones((S, S, 3)) * np.array([128, 84, 48], float)
    yy, xx = np.mgrid[0:S, 0:S]
    a *= (1 + 0.12 * np.sin(yy / 5.0 + 3 * noise(rng, S, S, 30)))[..., None]
    wood = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    mk = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, S - 1, S - 1], 16, fill=255)
    im.paste(wood, (pad, pad), mk)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([pad, pad, pad + S, pad + S], 16, outline=(78, 48, 26), width=4)
    c = pad + S / 2
    d.ellipse([c - S * 0.2, c - S * 0.2, c + S * 0.2, c + S * 0.2], fill=(98, 62, 34), outline=(66, 40, 22), width=3)
    d.ellipse([c - S * 0.08 - 8, c - S * 0.08 - 10, c + S * 0.02 - 8, c + S * 0.02 - 10], fill=(170, 120, 78))
    return im


def reel_end(e, seed):
    im = paper(RW, RH, seed).convert("RGBA")
    band = printed(RW, 220, e.get("color", "#a8322d"), ink_for(e.get("color", "#a8322d")), "B", seed, S=90)
    im.paste(band, (0, 0))
    im.paste(band.transpose(Image.FLIP_TOP_BOTTOM), (0, RH - 220))
    seal(im, RW / 2, 560, 170, MADDER, seed)
    d = ImageDraw.Draw(im)
    ctext(d, 820, e.get("line1", ""), fit(d, e.get("line1", ""), ROZHA, 84, RW - 200), INK, RW)
    ctext(d, 930, e.get("line2", ""), fit(d, e.get("line2", ""), LORA_I, 66, RW - 200), MADDER, RW)
    divider(im, RW / 2, 1070, HALDI, seed)
    d = ImageDraw.Draw(im)
    ctext(d, 1120, "Sodhani Biotech", font(POP_SB, 50), INK, RW)
    ctext(d, 1192, "Natural dyes & dye extracts · Jaipur", font(POP, 32), (110, 90, 70), RW)
    cta = e.get("cta", "DM us for samples")
    f = font(POP_SB, 40)
    tw = d.textlength(cta, font=f) + 80
    d.rounded_rectangle([RW / 2 - tw / 2, 1290, RW / 2 + tw / 2, 1370], 40, fill=INK)
    ctext(d, 1307, cta, f, PAPER, RW)
    ctext(d, 1420, HANDLE, font(POP, 30), (110, 90, 70), RW)
    return im.convert("RGB")


def reel(spec, out):
    seed = spec.get("seed", 3)
    rng = np.random.default_rng(seed)
    rows = spec["rows"][:5]
    cols = int(spec.get("cols", 4))
    ground = spec.get("ground", "#efe3cc")
    base = cloth(RW, RH, ground, seed).convert("RGBA")
    # text band on top (paper strip with border look)
    top_h = 420
    band = paper(RW, top_h, seed + 1).convert("RGBA")
    bd = ImageDraw.Draw(band)
    bd.line([(0, top_h - 6), (RW, top_h - 6)], fill=(*INK, 255), width=4)
    y = 120
    if spec.get("text_hindi"):
        ctext(bd, y, spec["text_hindi"], fit(bd, spec["text_hindi"], TIRO, 96, RW - 160), MADDER, RW)
        y += 140
    if spec.get("text"):
        ctext(bd, y, spec["text"], fit(bd, spec["text"], POP_SB, 46, RW - 160), INK, RW)
    lab_h = 150
    area_top, area_bot = top_h + 40, RH - lab_h - 40
    cell_w = RW / cols
    nrows = len(rows) * 2 if len(rows) <= 3 else len(rows)
    cell_h = (area_bot - area_top) / nrows
    S = int(min(cell_w, cell_h) * 0.86)
    positions = []
    for r in range(nrows):
        ri = r // 2 if len(rows) <= 3 else r
        for c in range(cols):
            x = (c + 0.5) * cell_w + (cell_w / 2 if r % 2 else 0) * 0
            yy = area_top + (r + 0.5) * cell_h
            positions.append((x + rng.normal(0, 3), yy + rng.normal(0, 3), ri))
    per = float(spec.get("stamp_seconds", 0.3))
    intro, hold, endd = 1.0, 1.6, 2.8
    total = intro + len(positions) * per + hold + endd
    stamp_times = [intro + k * per + per * 0.5 for k in range(len(positions))]
    audio = out + ".wav"
    raga_music(audio, total, stamp_times, seed)
    blk = wood_block(S)
    endimg = reel_end(spec.get("end", {}) | {"color": rows[0]["color"]}, seed)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RW}x{RH}", "-r", str(FPS),
           "-i", "-", "-i", audio, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    settled = base.copy()
    done = 0
    t_end = intro + len(positions) * per + hold
    for fi in range(int(total * FPS)):
        t = fi / FPS
        while done < len(positions) and t >= stamp_times[done]:
            x, y_, ri = positions[done]
            r = rows[ri]
            stamp(settled, r.get("motif", ["A", "B", "A", "B", "A"][ri]), S, x, y_, ink_for(r["color"]) if abs(lum(rgb(r["color"])) - lum(rgb(ground))) < 70 else rgb(r["color"]),
                  rng, rng.normal(0, 0.03))
            done += 1
        fr = settled.copy()
        fr.alpha_composite(band, (0, 0))
        k = min(len(positions) - 1, int((t - intro) / per)) if t >= intro else -1
        if 0 <= k < len(positions) and t < intro + len(positions) * per:
            u = (t - intro - k * per) / per
            x, y_, ri = positions[k]
            lift = max(0.0, abs(u - 0.5) * 2) ** 1.5          # 1 at start/end, 0 at the press
            sc = 1 + 0.12 * lift
            b = blk.resize((int(blk.size[0] * sc), int(blk.size[1] * sc)))
            fr.alpha_composite(b, (int(x - b.size[0] / 2 + 18 * lift), int(y_ - b.size[1] / 2 - 40 * lift)))
            r = rows[ri]
        if t >= intro and t < t_end:
            ri = positions[max(0, min(len(positions) - 1, k if k >= 0 else 0))][2]
            r = rows[ri]
            lay = Image.new("RGBA", (RW, lab_h), (*PAPER, 235))
            ld = ImageDraw.Draw(lay)
            ld.ellipse([RW / 2 - 300 - 34, 52, RW / 2 - 300 + 10, 96], fill=rgb(r["color"]), outline=INK, width=2)
            ld.text((RW / 2 - 270, 74), r["name"], font=fit(ld, r["name"], LORA_I, 42, 700), fill=INK, anchor="lm")
            fr.alpha_composite(lay, (0, RH - lab_h))
        fr = fr.convert("RGB")
        if t >= t_end:
            fr = Image.blend(fr, endimg, min(1.0, (t - t_end) / 0.5))
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    rc = p.wait()
    os.remove(audio)
    if rc:
        sys.exit("ffmpeg failed")
    print(f"{out}  ({total:.1f}s, blockprint, {len(positions)} stamps)")


def preview(out):
    """Sheet showing the day's motifs, repeat and border, to look at before rendering."""
    im = paper(1080, 1350, 1).convert("RGBA")
    border(im, "C", INK, 2, S=48, inset=22, color2=MADDER)
    rng = np.random.default_rng(3)
    for k, (m, x) in enumerate([("A", 270), ("B", 540), ("C", 810)]):
        stamp(im, m, 220, x, 250, [MADDER, INDIGO, INK][k], rng)
    fab = printed(840, 820, "#a8322d", ink_for("#a8322d"), "A", 5, S=130, style="dabu")
    im.paste(fab, (120, 420))
    im.convert("RGB").save(out, "JPEG", quality=88)
    print(out)


if __name__ == "__main__":
    mode, sp, out = sys.argv[1], sys.argv[2], sys.argv[3]
    spec = json.load(open(sp))
    if spec.get("date"):
        set_theme(patterns.theme_for(spec["date"]))
        print("pattern of the day:", patterns.describe(THEME))
    if mode == "carousel":
        carousel(spec, out)
    elif mode == "story":
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        story(spec, out)
    elif mode == "reel":
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        reel(spec, out)
    else:
        sys.exit("mode must be carousel, story or reel")
