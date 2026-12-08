# -*- coding: utf-8 -*-
"""
《制权》官网素材生成器（程序化绘制战术简报 / HUD 图版，可重复运行）
输出: assets/img/*.jpg
用法: python tools/genart.py            # 全部
      python tools/genart.py hero      # 只画首屏
      python tools/genart.py emblems   # 只画部队徽记
"""
import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "img")
os.makedirs(OUT, exist_ok=True)

INK = (10, 12, 16)
AMBER = (244, 193, 61)
BONE = (234, 231, 224)


# ---------------- 工具 ----------------
def canvas(h, w, stops):
    """纵向渐变画布，返回 (h, w, 3)"""
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    out = np.zeros((h, 3), np.float32)
    for c in range(3):
        out[:, c] = np.interp(ys, pos, cols[:, c])
    return np.repeat(out[:, None, :], w, axis=1)


def smooth_noise(w, h, scale, seed):
    rng = np.random.default_rng(seed)
    sw, sh = max(2, w // scale + 2), max(2, h // scale + 2)
    small = rng.random((sh, sw)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    a = np.asarray(im, np.float32) / 255.0
    return (a - a.min()) / max(1e-6, a.max() - a.min())


def glow(img, cx, cy, radius, color, strength=1.0, power=2.0):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(radius, 1.0)
    img += (np.exp(-(d ** power) * 2.4) * strength)[..., None] * np.array(color, np.float32)
    return img


def over(base, layer, alpha=1.0):
    arr = np.asarray(layer, np.float32)
    rgb, a = arr[..., :3], (arr[..., 3:4] / 255.0) * alpha
    h, w = rgb.shape[:2]
    base[:h, :w] = base[:h, :w] * (1 - a) + rgb * a
    return base


def screen(base, layer, alpha=1.0):
    arr = np.asarray(layer, np.float32)
    rgb, a = arr[..., :3], (arr[..., 3:4] / 255.0) * alpha
    h, w = rgb.shape[:2]
    base[:h, :w] = 255.0 - (255.0 - base[:h, :w]) * (1.0 - (rgb / 255.0) * a)
    return base


def grain(img, amount=4.5, chroma=1.2, seed=20261208):
    h, w = img.shape[:2]
    rng = np.random.default_rng(seed)
    img += rng.normal(0, amount, (h, w, 1)).astype(np.float32)
    img += rng.normal(0, chroma, (h, w, 3)).astype(np.float32)
    return img


def vignette(img, strength=0.5, power=1.5):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = (xx / w - 0.5) * 2, (yy / h - 0.5) * 2
    r = np.sqrt(nx ** 2 + ny ** 2) / 1.4142
    return img * np.clip(1 - strength * r ** power, 0, 1)[..., None]


def finish(img, name, quality=88):
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")
    p = os.path.join(OUT, name)
    im.save(p, quality=quality, optimize=True, progressive=True)
    print("saved", name, os.path.getsize(p) // 1024, "KB")
    return im


# ---------------- 等高线 ----------------
def contour_lines(w, h, levels=9, scale=140, seed=7, thickness=0.055):
    """返回 0..1 的等高线蒙版"""
    f = (smooth_noise(w, h, scale, seed) * 0.62
         + smooth_noise(w, h, scale // 2 + 7, seed + 1) * 0.26
         + smooth_noise(w, h, 26, seed + 2) * 0.12)
    band = np.mod(f * levels, 1.0)
    mask = np.clip(1.0 - band / thickness, 0, 1)
    # 主等高线（每 3 条加粗）
    major = np.clip(1.0 - np.mod(f * levels / 3.0, 1.0) / (thickness * 1.5), 0, 1)
    return mask.astype(np.float32), major.astype(np.float32)


def grid_layer(w, h, step, color, alpha, thick=1, scale=1):
    layer = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x in range(0, w + 1, step):
        d.line([(x * scale, 0), (x * scale, h * scale)], fill=color + (alpha,), width=thick * scale)
    for y in range(0, h + 1, step):
        d.line([(0, y * scale), (w * scale, y * scale)], fill=color + (alpha,), width=thick * scale)
    return layer.resize((w, h), Image.LANCZOS)


def ticks_layer(w, h, color, step=40, length=6, alpha=110):
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x in range(0, w, step):
        ln = length * 2 if x % (step * 5) == 0 else length
        d.line([(x, 0), (x, ln)], fill=color + (alpha,), width=1)
    for y in range(0, h, step):
        ln = length * 2 if y % (step * 5) == 0 else length
        d.line([(0, y), (ln, y)], fill=color + (alpha,), width=1)
    return layer


def lock_box(d, x, y, s, color, width=2, cut=0.28):
    """瞄准框（四角）"""
    c = s * cut
    for sx, sy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        x0 = x + sx * s
        y0 = y + sy * s
        d.line([(x0, y0), (x0 + (c if sx == 0 else -c), y0)], fill=color, width=width)
        d.line([(x0, y0), (x0, y0 + (c if sy == 0 else -c))], fill=color, width=width)


# ---------------- 1. 首屏 ----------------
def hero(w=2560, h=1440):
    img = canvas(h, w, [(0, (8, 10, 13)), (0.45, (12, 15, 20)), (0.75, (16, 20, 26)), (1, (9, 11, 14))])

    # 等高线地形（右侧大面积，像作战图）
    m, major = contour_lines(w, h, levels=12, scale=120, seed=11, thickness=0.030)
    ember_tint = np.array([196, 158, 74], np.float32)
    dim_tint = np.array([70, 84, 96], np.float32)
    field = m[..., None] * dim_tint * 0.62 + major[..., None] * ember_tint * 0.30
    # 右侧更亮，左侧压暗给文字留位置
    falloff = np.clip((np.linspace(0, 1, w)[None, :] - 0.18) / 0.55, 0, 1) ** 0.8
    img += field * falloff[..., None] * 0.78

    # 雷达圈
    S = 2
    layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = w * 0.72 * S, h * 0.46 * S
    for i, r in enumerate((0.16, 0.27, 0.38, 0.49)):
        a = 150 - i * 20
        d.ellipse([cx - w * r, cy - h * r * (w / h) * 0.62, cx + w * r, cy + h * r * (w / h) * 0.62],
                  outline=(226, 200, 130, a), width=2 * S)
    # 扫描扇形
    sweep = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sweep)
    ds.pieslice([cx - w * 0.49, cy - h * 0.30, cx + w * 0.49, cy + h * 0.30], -128, -84,
                fill=(244, 193, 61, 46))
    sweep = sweep.filter(ImageFilter.GaussianBlur(w * 0.012))
    over(img, layer.resize((w, h), Image.LANCZOS), 1.0)
    screen(img, sweep.resize((w, h), Image.LANCZOS), 1.0)

    # 网格与刻度
    over(img, grid_layer(w, h, 80, (120, 140, 150), 30), 1.0)
    over(img, ticks_layer(w, h, (170, 186, 196), step=40, length=7, alpha=70), 1.0)

    # 瞄准框
    hud = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dh = ImageDraw.Draw(hud)
    for (x, y, s, a) in ((0.78, 0.30, 0.075, 210), (0.60, 0.62, 0.05, 160), (0.88, 0.70, 0.04, 130)):
        lock_box(dh, x * w * S, y * h * S, s * w * S, (244, 193, 61, a), width=2 * S)
    # 一条战术航线
    dh.line([(0.14 * w * S, 0.90 * h * S), (0.44 * w * S, 0.74 * h * S), (0.60 * w * S, 0.79 * h * S),
             (0.86 * w * S, 0.58 * h * S)], fill=(244, 193, 61, 120), width=2 * S, joint="curve")
    for px, py in ((0.44, 0.74), (0.60, 0.79)):
        dh.ellipse([px * w * S - 4 * S, py * h * S - 4 * S, px * w * S + 4 * S, py * h * S + 4 * S],
                   outline=(244, 193, 61, 220), width=2 * S)
    over(img, hud.resize((w, h), Image.LANCZOS), 1.0)

    # 左下：危险斜纹
    stripe = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dstr = ImageDraw.Draw(stripe)
    for i in range(-h, w, 46):
        dstr.line([(i, h), (i + h, 0)], fill=(244, 193, 61, 12), width=14)
    mask = np.zeros((h, w), np.float32)
    mask[int(h * 0.62):, :int(w * 0.46)] = 1.0
    arr = np.asarray(stripe, np.float32)
    arr[..., 3] *= mask
    over(img, Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"), 1.0)

    # 左侧压暗，给标题区
    shade = np.zeros((h, w, 3), np.float32)
    xs = np.linspace(0, 1, w)[None, :]
    k = np.clip(1.25 - xs * 1.7, 0, 1) ** 1.2
    img *= (1 - k * 0.72)[..., None]
    img = glow(img, w * 0.20, h * 0.74, w * 0.30, (26, 22, 14), 1.0, 1.6)

    img = vignette(img, 0.52, 1.4)
    img = grain(img, 4.2, 1.2)
    im = finish(img, "hero-tactical.jpg", 88)
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=55, threshold=2))
    im.save(os.path.join(OUT, "hero-tactical.jpg"), quality=88, optimize=True, progressive=True)

    cw, ch = im.size
    th = int(cw / 1.91)
    top = int(ch * 0.30)
    im.crop((0, top, cw, min(ch, top + th))).resize((1200, 630), Image.LANCZOS).save(
        os.path.join(OUT, "og-cover.jpg"), quality=86, optimize=True, progressive=True)
    print("saved og-cover.jpg")


# ---------------- 2. 作战图（等高线） ----------------
def plate_contour(w=1600, h=1200):
    img = canvas(h, w, [(0, (11, 13, 17)), (0.55, (14, 17, 22)), (1, (9, 11, 14))])
    m, major = contour_lines(w, h, levels=11, scale=120, seed=31)
    img += m[..., None] * np.array([64, 78, 90], np.float32) * 0.95
    img += major[..., None] * np.array([190, 156, 78], np.float32) * 0.45
    over(img, grid_layer(w, h, 100, (120, 140, 150), 18), 1.0)
    over(img, ticks_layer(w, h, (170, 186, 196), step=50, length=8, alpha=60), 1.0)
    S = 2
    hud = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(hud)
    # 一条进攻路线
    pts = [(0.12, 0.82), (0.30, 0.66), (0.46, 0.70), (0.62, 0.46), (0.84, 0.34)]
    d.line([(x * w * S, y * h * S) for x, y in pts], fill=(244, 193, 61, 190), width=3 * S, joint="curve")
    for x, y in pts[1:-1]:
        d.ellipse([x * w * S - 6 * S, y * h * S - 6 * S, x * w * S + 6 * S, y * h * S + 6 * S],
                  outline=(244, 193, 61, 230), width=2 * S)
    lock_box(d, 0.62 * w * S, 0.30 * h * S, 0.16 * w * S, (244, 193, 61, 170), width=2 * S)
    over(img, hud.resize((w, h), Image.LANCZOS), 1.0)
    img = vignette(img, 0.55, 1.4)
    img = grain(img, 5.0, 1.4)
    finish(img, "plate-contour.jpg", 87)


# ---------------- 3. 雷达 ----------------
def plate_radar(w=1400, h=1400):
    img = canvas(h, w, [(0, (10, 12, 16)), (0.5, (13, 16, 21)), (1, (8, 10, 13))])
    cx, cy, R = w * 0.5, h * 0.5, w * 0.42
    img = glow(img, cx, cy, R * 1.25, (22, 26, 20), 1.0, 1.7)

    # 扫描扇形（渐变）
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ang = (np.degrees(np.arctan2(yy - cy, xx - cx)) + 360) % 360
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / R
    inside = np.clip(1.0 - dist, 0, 1)
    band = np.clip(1.0 - np.abs(((ang - 300 + 180) % 360 - 180)) / 62.0, 0, 1) ** 1.6
    sweep = (band * inside)[..., None] * np.array([244, 193, 61], np.float32) * 0.42
    img += sweep

    S = 2
    layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(5):
        r = R * (0.22 + i * 0.195)
        d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
                  outline=(210, 196, 158, 110 - i * 14), width=2 * S)
    # 十字与刻度
    for a in range(0, 360, 15):
        ln = R * (0.06 if a % 45 else 0.1)
        rad = math.radians(a)
        d.line([(cx * S, cy * S), (cx * S + math.cos(rad) * R * S, cy * S + math.sin(rad) * R * S)],
               fill=(150, 160, 168, 26 if a % 45 else 46), width=1 * S)
        d.line([((cx + math.cos(rad) * R * S), (cy + math.sin(rad) * R * S)),
                ((cx + math.cos(rad) * (R - ln) * S), (cy + math.sin(rad) * (R - ln) * S))],
               fill=(220, 200, 150, 150), width=2 * S)
    over(img, layer.resize((w, h), Image.LANCZOS), 1.0)

    # 目标点
    rnd = random.Random(5)
    blip = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    db = ImageDraw.Draw(blip)
    for i in range(9):
        a = rnd.uniform(0, math.tau)
        r = R * rnd.uniform(0.18, 0.92)
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        s = rnd.uniform(3, 7)
        db.ellipse([x - s, y - s, x + s, y + s], fill=(244, 193, 61, rnd.randint(150, 240)))
    screen(img, blip.filter(ImageFilter.GaussianBlur(3)), 1.0)
    over(img, blip, 1.0)
    img = glow(img, cx, cy, R * 0.10, (90, 76, 40), 0.9, 1.4)
    img = vignette(img, 0.58, 1.4)
    img = grain(img, 5.0, 1.5)
    finish(img, "plate-radar.jpg", 87)


# ---------------- 4. 指挥面板 ----------------
def plate_ops(w=1600, h=1000):
    img = canvas(h, w, [(0, (12, 14, 19)), (0.5, (15, 18, 24)), (1, (9, 11, 15))])
    over(img, grid_layer(w, h, 64, (120, 140, 150), 20), 1.0)
    S = 2
    layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # 条形图
    rnd = random.Random(17)
    for i in range(16):
        bx = (0.08 + i * 0.055) * w * S
        bh = rnd.uniform(0.06, 0.30) * h * S
        d.rectangle([bx, (0.86 * h * S) - bh, bx + 0.028 * w * S, 0.86 * h * S],
                    fill=(244, 193, 61, rnd.randint(70, 190)))
    # 折线
    pts = [(0.08 * w * S + i * 0.055 * w * S, (0.74 - math.sin(i * 0.9) * 0.06 - rnd.uniform(0, 0.05)) * h * S)
           for i in range(16)]
    d.line(pts, fill=(226, 231, 236, 190), width=2 * S, joint="curve")
    # 面板框
    for (x, y, ww, hh) in ((0.06, 0.10, 0.40, 0.34), (0.52, 0.10, 0.42, 0.34), (0.06, 0.50, 0.88, 0.30)):
        d.rectangle([x * w * S, y * h * S, (x + ww) * w * S, (y + hh) * h * S],
                    outline=(170, 186, 196, 90), width=2 * S)
        d.line([(x * w * S, (y + hh + 0.02) * h * S), ((x + 0.10) * w * S, (y + hh + 0.02) * h * S)],
               fill=(244, 193, 61, 210), width=3 * S)
    # 波形
    wave = [(0.56 * w * S + i * 0.018 * w * S,
             (0.30 + math.sin(i * 0.7) * 0.055 * (1 if i % 3 else 0.4)) * h * S) for i in range(22)]
    d.line(wave, fill=(244, 193, 61, 150), width=2 * S, joint="curve")
    over(img, layer.resize((w, h), Image.LANCZOS), 1.0)
    img = glow(img, w * 0.2, h * 0.2, w * 0.3, (24, 24, 16), 0.8, 1.6)
    img = vignette(img, 0.5, 1.4)
    img = grain(img, 4.6, 1.3)
    finish(img, "plate-ops.jpg", 87)


# ---------------- 5. 部队徽记 ----------------
def emblems():
    marks = ["chevron", "shield", "ring", "wing"]
    for idx, name in enumerate(marks):
        w = h = 720
        plate = canvas(h, w, [(0, (18, 21, 27)), (0.6, (13, 15, 20)), (1, (10, 12, 16))])
        over(plate, grid_layer(w, h, 45, (120, 140, 150), 22), 1.0)
        S = 2
        layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        c = (w, h)
        R = 240
        dim = (196, 190, 178, 216)
        hot = (244, 193, 61, 255)
        if name == "chevron":
            for i, off in enumerate((-70, 0, 70)):
                col = hot if i == 1 else dim
                d.polygon([(c[0] - 190, c[1] + off - 60), (c[0], c[1] + off + 60),
                           (c[0] + 190, c[1] + off - 60), (c[0] + 190, c[1] + off - 34),
                           (c[0], c[1] + off + 86), (c[0] - 190, c[1] + off - 34)],
                          fill=col)
        elif name == "shield":
            d.polygon([(c[0], c[1] - R), (c[0] + R * 0.82, c[1] - R * 0.42),
                       (c[0] + R * 0.66, c[1] + R * 0.52), (c[0], c[1] + R),
                       (c[0] - R * 0.66, c[1] + R * 0.52), (c[0] - R * 0.82, c[1] - R * 0.42)],
                      outline=dim, width=8)
            d.line([(c[0], c[1] - R * 0.45), (c[0], c[1] + R * 0.62)], fill=hot, width=12)
            d.line([(c[0] - R * 0.40, c[1] - R * 0.05), (c[0] + R * 0.40, c[1] - R * 0.05)],
                   fill=hot, width=12)
        elif name == "ring":
            d.ellipse([c[0] - R, c[1] - R, c[0] + R, c[1] + R], outline=dim, width=8)
            d.arc([c[0] - R * 0.62, c[1] - R * 0.62, c[0] + R * 0.62, c[1] + R * 0.62],
                  150, 30, fill=hot, width=14)
            d.line([(c[0] + R * 0.62, c[1]), (c[0] + R * 1.02, c[1])], fill=hot, width=10)
        else:
            d.line([(c[0] - R, c[1] + 40), (c[0], c[1] - 70), (c[0] + R, c[1] + 40)],
                   fill=dim, width=12, joint="curve")
            d.line([(c[0] - R * 0.72, c[1] + 110), (c[0], c[1] + 10), (c[0] + R * 0.72, c[1] + 110)],
                   fill=hot, width=12, joint="curve")
        layer = layer.resize((w, h), Image.LANCZOS)
        over(plate, layer, 1.0)
        screen(plate, layer.filter(ImageFilter.GaussianBlur(14)), 0.55)
        plate = vignette(plate, 0.5, 1.5)
        plate = grain(plate, 5.0, 1.4)
        finish(plate, f"emblem-{idx + 1}.jpg", 88)


if __name__ == "__main__":
    import sys
    only = sys.argv[1:] or ["hero", "contour", "radar", "ops", "emblems"]
    if "hero" in only:
        hero()
    if "contour" in only:
        plate_contour()
    if "radar" in only:
        plate_radar()
    if "ops" in only:
        plate_ops()
    if "emblems" in only:
        emblems()
    print("ALL DONE")
