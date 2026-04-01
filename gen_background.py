"""
claude-term launcher background generator.
Cyberpunk 2077-style chrome crab claw — aggressive, industrial, neon-edged.
Outputs launcher_bg.png at 820x560.
Requires: Pillow, numpy
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 820, 560
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "launcher_bg.png")

# ── Colours ─────────────────────────────────────────────────────────────────
BG_DARK  = (6, 8, 18)
CYAN     = (0, 238, 255)
CYAN_DIM = (0, 60, 80)

# Chrome palette — high contrast brushed-metal
CHR_WHITE  = (200, 210, 225)
CHR_LIGHT  = (150, 165, 185)
CHR_MID    = (90, 105, 130)
CHR_DARK   = (40, 48, 68)
CHR_SHADOW = (18, 22, 38)

GRID_DOT = (0, 20, 30)


def lerp(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


# ── Background ──────────────────────────────────────────────────────────────
Y, X = np.mgrid[0:H, 0:W]
cx, cy = int(W * 0.55), int(H * 0.48)
dist = np.sqrt(((X - cx) / W) ** 2 + ((Y - cy) / H) ** 2)
dist_n = np.clip(dist / dist.max(), 0, 1) ** 0.5

arr = np.zeros((H, W, 3), dtype=np.uint8)
arr[:, :, 0] = np.clip(BG_DARK[0] + 14 * (1 - dist_n), 0, 255).astype(np.uint8)
arr[:, :, 1] = np.clip(BG_DARK[1] + 20 * (1 - dist_n), 0, 255).astype(np.uint8)
arr[:, :, 2] = np.clip(BG_DARK[2] + 30 * (1 - dist_n), 0, 255).astype(np.uint8)

img = Image.fromarray(arr, "RGB").convert("RGBA")
draw = ImageDraw.Draw(img)

# Dot grid
for gx in range(0, W + 48, 48):
    for gy in range(0, H + 48, 48):
        draw.point((gx, gy), fill=GRID_DOT)

# Faint scan lines
for y in range(0, H, 3):
    draw.line([(0, y), (W, y)], fill=(0, 0, 0, 18), width=1)


# ── Drawing layers ──────────────────────────────────────────────────────────
claw = Image.new("RGBA", (W, H), (0, 0, 0, 0))
cd = ImageDraw.Draw(claw)

OX, OY = int(W * 0.56), int(H * 0.48)
SC = 1.8


def s(x, y):
    return (int(OX + x * SC), int(OY + y * SC))


# ── Chrome gradient fill ────────────────────────────────────────────────────
def fill_chrome(poly, angle_deg=90):
    """Fill polygon with vertical chrome gradient."""
    ys = [p[1] for p in poly]
    ymin, ymax = min(ys), max(ys)
    if ymax == ymin:
        return
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    ga = np.zeros((H, W, 4), dtype=np.uint8)
    for y in range(max(0, ymin), min(H, ymax + 1)):
        t = (y - ymin) / (ymax - ymin)
        if t < 0.25:
            c = lerp(CHR_SHADOW, CHR_MID, t / 0.25)
        elif t < 0.4:
            c = lerp(CHR_MID, CHR_WHITE, (t - 0.25) / 0.15)
        elif t < 0.5:
            c = CHR_WHITE
        elif t < 0.65:
            c = lerp(CHR_WHITE, CHR_MID, (t - 0.5) / 0.15)
        else:
            c = lerp(CHR_MID, CHR_DARK, (t - 0.65) / 0.35)
        ga[y, :, :3] = c
        ga[y, :, 3] = 255
    grad = Image.fromarray(ga, "RGBA")
    masked = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    masked.paste(grad, mask=mask)
    result = Image.alpha_composite(claw, masked)
    claw.paste(result)


# ── Upper pincer ────────────────────────────────────────────────────────────
upper = [
    s(-5, -8), s(5, -20), s(18, -42), s(35, -65),
    s(55, -85), s(78, -100), s(100, -108), s(120, -110),
    s(135, -105), s(145, -95), s(148, -82), s(142, -70),
    s(130, -62), s(112, -58), s(90, -52), s(68, -42),
    s(48, -30), s(30, -18), s(15, -8), s(5, 0),
    s(-5, -8),
]
# Inner edge (the biting surface) — straighter, blade-like
upper_inner = [
    s(5, 0), s(15, -8), s(30, -18), s(48, -30),
    s(68, -42), s(90, -52), s(112, -58), s(130, -62),
]

fill_chrome(upper)
cd = ImageDraw.Draw(claw)

# Panel lines (mechanical segments)
for tx in [0.2, 0.35, 0.5, 0.65, 0.8]:
    idx = int(tx * (len(upper) - 2))
    mirror = len(upper) - 2 - idx
    cd.line([upper[idx], upper[min(mirror, len(upper) - 1)]], fill=(*CHR_SHADOW, 200), width=1)

# Specular edge along outer curve
for i in range(2, 12):
    cd.line([upper[i], upper[i + 1]], fill=(*CHR_WHITE, 220), width=2)


# ── Lower pincer ────────────────────────────────────────────────────────────
lower = [
    s(-5, 8), s(5, 18), s(15, 32), s(30, 50),
    s(48, 65), s(68, 76), s(88, 82), s(105, 84),
    s(118, 80), s(126, 72), s(128, 62), s(122, 52),
    s(110, 44), s(92, 38), s(72, 30), s(52, 20),
    s(35, 12), s(18, 5), s(5, 0),
    s(-5, 8),
]
lower_inner = [
    s(5, 0), s(18, 5), s(35, 12), s(52, 20),
    s(72, 30), s(92, 38), s(110, 44),
]

fill_chrome(lower)
cd = ImageDraw.Draw(claw)

for tx in [0.2, 0.4, 0.6, 0.8]:
    idx = int(tx * (len(lower) - 2))
    mirror = len(lower) - 2 - idx
    cd.line([lower[idx], lower[min(mirror, len(lower) - 1)]], fill=(*CHR_SHADOW, 200), width=1)

for i in range(2, 10):
    cd.line([lower[i], lower[i + 1]], fill=(*CHR_WHITE, 200), width=2)


# ── Serrated teeth — mantis-blade style ─────────────────────────────────────
# Sharp, elongated triangles along inner edges pointing into the gap

# Upper teeth (pointing downward into gap)
for i in range(1, len(upper_inner) - 1):
    bx, by = upper_inner[i]
    # Next point for direction
    nx, ny = upper_inner[i + 1]
    # Perpendicular direction (into gap = downward-ish)
    dx, dy = nx - bx, ny - by
    length = math.sqrt(dx * dx + dy * dy)
    if length == 0:
        continue
    # Perpendicular: rotate 90 degrees clockwise
    px, py = dy / length, -dx / length
    tooth_h = int(12 * SC)
    tooth_w = int(3 * SC)
    tip = (int(bx + px * tooth_h), int(by + py * tooth_h))
    left = (int(bx - dx / length * tooth_w), int(by - dy / length * tooth_w))
    right = (int(bx + dx / length * tooth_w), int(by + dy / length * tooth_w))
    cd.polygon([tip, left, right], fill=CHR_LIGHT)
    cd.line([left, tip], fill=(*CHR_WHITE, 180), width=1)

# Lower teeth (pointing upward into gap)
for i in range(1, len(lower_inner) - 1):
    bx, by = lower_inner[i]
    nx, ny = lower_inner[i + 1]
    dx, dy = nx - bx, ny - by
    length = math.sqrt(dx * dx + dy * dy)
    if length == 0:
        continue
    # Perpendicular: rotate 90 degrees counter-clockwise (into gap = upward)
    px, py = -dy / length, dx / length
    tooth_h = int(10 * SC)
    tooth_w = int(3 * SC)
    tip = (int(bx + px * tooth_h), int(by + py * tooth_h))
    left = (int(bx - dx / length * tooth_w), int(by - dy / length * tooth_w))
    right = (int(bx + dx / length * tooth_w), int(by + dy / length * tooth_w))
    cd.polygon([tip, left, right], fill=CHR_LIGHT)
    cd.line([left, tip], fill=(*CHR_WHITE, 180), width=1)


# ── Joint / pivot ───────────────────────────────────────────────────────────
joint = [
    s(-15, -22), s(0, -30), s(12, -22), s(18, -10),
    s(18, 10), s(12, 22), s(0, 30), s(-15, 22),
    s(-22, 12), s(-25, 0), s(-22, -12),
]
fill_chrome(joint)
cd = ImageDraw.Draw(claw)

# Concentric hydraulic rings
for r in [18, 14, 10, 6]:
    cd.ellipse([s(-r, -r), s(r, r)], fill=None, outline=CHR_DARK, width=2)
cd.ellipse([s(-8, -8), s(8, 8)], fill=CHR_MID, outline=CHR_LIGHT, width=2)
cd.ellipse([s(-4, -4), s(4, 4)], fill=CHR_WHITE)

# Bolt heads
for angle in range(0, 360, 60):
    bx = int(OX + 22 * SC * math.cos(math.radians(angle)))
    by = int(OY + 22 * SC * math.sin(math.radians(angle)))
    cd.ellipse([(bx - 3, by - 3), (bx + 3, by + 3)], fill=CHR_DARK, outline=CHR_MID)


# ── Arm segment ─────────────────────────────────────────────────────────────
arm = [
    s(-25, -16), s(-50, -20), s(-80, -22), s(-110, -20),
    s(-135, -16), s(-150, -10), s(-158, 0), s(-150, 10),
    s(-135, 16), s(-110, 20), s(-80, 22), s(-50, 20),
    s(-25, 16),
]
fill_chrome(arm)
cd = ImageDraw.Draw(claw)

# Segment lines
for seg_x in [-35, -55, -75, -95, -115, -135]:
    cd.line([s(seg_x, -21), s(seg_x, 21)], fill=(*CHR_SHADOW, 220), width=1)
    cd.line([s(seg_x + 1, -17), s(seg_x + 1, 17)], fill=(*CHR_LIGHT, 80), width=1)

# Specular strip
arm_spec = [
    s(-30, -8), s(-60, -10), s(-100, -10), s(-140, -6),
    s(-140, -2), s(-100, -4), s(-60, -4), s(-30, -4),
]
cd.polygon(arm_spec, fill=(*CHR_WHITE, 150))

# Hydraulic lines
cd.line([s(-30, 14), s(-140, 10)], fill=CHR_MID, width=3)
cd.line([s(-30, 14), s(-140, 10)], fill=(*CHR_WHITE, 80), width=1)
cd.line([s(-32, 18), s(-138, 14)], fill=CHR_DARK, width=2)

# Endcap
cd.ellipse([s(-155, -8), s(-145, 8)], fill=CHR_DARK, outline=CHR_MID, width=2)


# ── Circuit traces ──────────────────────────────────────────────────────────
trace_col = (*CYAN_DIM, 50)
for angle in [15, -15, 170, 195, -40, 40]:
    length = 60 + int(20 * abs(math.sin(math.radians(angle * 3))))
    ex = int(OX + length * SC * math.cos(math.radians(angle)))
    ey = int(OY + length * SC * math.sin(math.radians(angle)))
    cd.line([(OX, OY), (ex, ey)], fill=trace_col, width=1)
    kx = ex + int(15 * SC * math.cos(math.radians(angle + 90)))
    ky = ey + int(15 * SC * math.sin(math.radians(angle + 90)))
    cd.line([(ex, ey), (kx, ky)], fill=trace_col, width=1)
    cd.ellipse([(kx - 2, ky - 2), (kx + 2, ky + 2)], fill=trace_col)


# ── Neon edge glow — aggressive 2077 cyan ──────────────────────────────────
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)

for outline, w in [(upper, 3), (lower, 3), (joint, 2), (arm, 2)]:
    for i in range(len(outline) - 1):
        gd.line([outline[i], outline[i + 1]], fill=(*CYAN, 220), width=w)

# Extra bright inner gap edges
for pts in [upper_inner, lower_inner]:
    for i in range(len(pts) - 1):
        gd.line([pts[i], pts[i + 1]], fill=(*CYAN, 255), width=3)

# Tooth tips glow
for i in range(1, len(upper_inner) - 1):
    bx, by = upper_inner[i]
    gd.ellipse([(bx - 3, by - 3), (bx + 3, by + 3)], fill=(*CYAN, 180))
for i in range(1, len(lower_inner) - 1):
    bx, by = lower_inner[i]
    gd.ellipse([(bx - 3, by - 3), (bx + 3, by + 3)], fill=(*CYAN, 180))

# Multi-pass bloom
glow_wide = glow.filter(ImageFilter.GaussianBlur(radius=22))
glow_med = glow.filter(ImageFilter.GaussianBlur(radius=8))
glow_tight = glow.filter(ImageFilter.GaussianBlur(radius=2))

# ── Compose ─────────────────────────────────────────────────────────────────
img = Image.alpha_composite(img, glow_wide)
img = Image.alpha_composite(img, glow_med)
img = Image.alpha_composite(img, claw)
img = Image.alpha_composite(img, glow_tight)

# ── HUD corners ─────────────────────────────────────────────────────────────
draw = ImageDraw.Draw(img)
C_LEN, M = 36, 14
for (x1, y1, xd, yd) in [
    (M, M, 1, 1), (W - M, M, -1, 1),
    (M, H - M, 1, -1), (W - M, H - M, -1, -1),
]:
    draw.line([(x1, y1), (x1 + xd * C_LEN, y1)], fill=(*CYAN, 120), width=1)
    draw.line([(x1, y1), (x1, y1 + yd * C_LEN)], fill=(*CYAN, 120), width=1)

# Watermark
try:
    wm_font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 10)
except Exception:
    wm_font = ImageFont.load_default()
draw.text((W - 105, H - 22), "// CHROME v2.0", fill=(*CYAN_DIM, 80), font=wm_font)

# ── Save ────────────────────────────────────────────────────────────────────
img = img.convert("RGB")
img.save(OUT, "PNG", optimize=True)
print(f"Background saved -> {OUT}")
