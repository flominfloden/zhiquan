# -*- coding: utf-8 -*-
"""
FLOMIN 官网素材生成器（程序化绘制，可重复运行、结果稳定）
设计语言：冷调工业极简 + 单一余烬橙点缀 + 粗颗粒胶片感
输出: assets/img/*.jpg
用法: python tools/genart.py
"""
import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "img")
os.makedirs(OUT, exist_ok=True)

EMBER = (228, 71, 31)


# ---------------- 基础工具 ----------------
def vgrad(h, w, stops):
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    out = np.zeros((h, 3), np.float32)
    for c in range(3):
        out[:, c] = np.interp(ys, pos, cols[:, c])
    return np.repeat(out[:, None, :], w, axis=1)


def glow(img, cx, cy, radius, color, strength=1.0, power=2.0):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(radius, 1.0)
    m = np.exp(-(d ** power) * 2.4) * strength
    img += m[..., None] * np.array(color, np.float32)
    return img


def over_paste(base, layer_img, alpha=1.0):
    arr = np.asarray(layer_img, np.float32)
    rgb, a = arr[..., :3], (arr[..., 3:4] / 255.0) * alpha
    h, w = rgb.shape[:2]
    base[:h, :w] = base[:h, :w] * (1 - a) + rgb * a
    return base


def screen_paste(base, layer_img, alpha=1.0):
    arr = np.asarray(layer_img, np.float32)
    rgb, a = arr[..., :3], (arr[..., 3:4] / 255.0) * alpha
    h, w = rgb.shape[:2]
    base[:h, :w] = 255.0 - (255.0 - base[:h, :w]) * (1.0 - (rgb / 255.0) * a)
    return base


def grain(img, amount=6.0, chroma=1.5, seed=20261208):
    h, w = img.shape[:2]
    rng = np.random.default_rng(seed)
    img += rng.normal(0, amount, (h, w, 1)).astype(np.float32)
    img += rng.normal(0, chroma, (h, w, 3)).astype(np.float32)
    return img


def vignette(img, strength=0.5, power=1.6):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = (xx / w - 0.5) * 2.0, (yy / h - 0.5) * 2.0
    r = np.sqrt(nx ** 2 + ny ** 2) / 1.4142
    return img * np.clip(1.0 - strength * (r ** power), 0, 1)[..., None]


def finish(img, name, quality=88, size=None):
    img = np.clip(img, 0, 255).astype(np.uint8)
    im = Image.fromarray(img, "RGB")
    if size:
        im = im.resize(size, Image.LANCZOS)
    p = os.path.join(OUT, name)
    if p.lower().endswith((".jpg", ".jpeg")):
        im.save(p, quality=quality, optimize=True, progressive=True)
    else:
        im.save(p)
    print("saved", name, os.path.getsize(p) // 1024, "KB")


def dust_layer(w, h, count=1500, seed=23, y0=0.05, warm=True):
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rnd = random.Random(seed)
    tint = (214, 200, 180) if warm else (200, 205, 214)
    for _ in range(count):
        x = rnd.uniform(-20, w + 20)
        y = rnd.uniform(h * y0, h)
        r = rnd.uniform(0.6, 2.4) * (1 + (y / h) * 1.5)
        a = int(rnd.triangular(5, 64, 12))
        d.ellipse([x - r, y - r, x + r, y + r], fill=tint + (a,))
    return layer.filter(ImageFilter.GaussianBlur(0.7))


def ring_band_pts(cx, cy, rx, ry, band, a0, a1, steps=260, shrink=1.0):
    """返回环带多边形的点集（外弧 + 内弧反向）"""
    outer, inner = [], []
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        outer.append((cx + rx * shrink * math.cos(t), cy + ry * shrink * math.sin(t)))
        inner.append((cx + (rx * shrink - band) * math.cos(t), cy + (ry * shrink - band) * math.sin(t)))
    return outer + inner[::-1]


# ---------------- 1. 主视觉 ----------------
def hero(w=2560, h=1440):
    horizon = int(h * 0.745)
    img = vgrad(h, w, [
        (0.00, (9, 10, 12)),
        (0.30, (15, 17, 20)),
        (0.52, (24, 26, 30)),
        (0.66, (40, 32, 28)),
        (0.725, (86, 52, 34)),
        (0.748, (42, 29, 24)),
        (0.80, (17, 18, 21)),
        (0.92, (13, 14, 16)),
        (1.00, (10, 11, 13)),
    ])
    # 大气散射
    img = glow(img, w * 0.60, horizon - h * 0.02, h * 0.42, (52, 30, 20), 1.0, 1.7)
    img = glow(img, w * 0.60, horizon - h * 0.015, h * 0.12, (128, 66, 38), 0.85, 1.5)
    img = glow(img, w * 0.60, horizon - h * 0.012, h * 0.035, (196, 106, 60), 0.7, 1.3)

    # 巨环：椭圆中心落在画面下方，只露出上方破带
    S = 2
    layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = w * 0.40 * S, h * 1.06 * S
    rx, ry = w * 1.02 * S, h * 0.70 * S
    band = h * 0.052 * S
    segs = [(196, 214, 1.000), (217, 246, 1.012), (250, 288, 0.985), (292, 344, 1.004)]
    for a0, a1, sh in segs:
        pts = ring_band_pts(cx, cy, rx, ry, band, a0, a1, shrink=sh)
        d.polygon(pts, fill=(46, 49, 56, 255))
    # 环体上的纵向分格，让结构读得出体积
    seg_line = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dseg = ImageDraw.Draw(seg_line)
    for a0, a1, sh in segs:
        step = (a1 - a0) / max(2, int((a1 - a0) / 2.6))
        a = a0
        while a < a1:
            t = math.radians(a)
            x0 = cx + (rx * sh - band * 0.1) * math.cos(t)
            y0 = cy + (ry * sh - band * 0.1) * math.sin(t)
            x1 = cx + (rx * sh - band * 0.92) * math.cos(t)
            y1 = cy + (ry * sh - band * 0.92) * math.sin(t)
            dseg.line([(x0, y0), (x1, y1)], fill=(24, 26, 31, 235), width=int(max(2, band * 0.07)))
            a += step
    seg_line = seg_line.filter(ImageFilter.GaussianBlur(band * 0.03))
    # 环下沿的余烬反光（受地平线逆光）
    rim = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(rim)
    for a0, a1, sh in segs:
        pts = ring_band_pts(cx, cy, rx, ry, band, a0 + 1.2, a1 - 1.2, shrink=sh - 0.00042)
        dr.polygon(pts, fill=(232, 116, 66, 210))
    rim = rim.filter(ImageFilter.GaussianBlur(band * 0.30))
    # 环上沿的冷反光
    top = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    dt = ImageDraw.Draw(top)
    for a0, a1, sh in segs:
        pts = ring_band_pts(cx, cy, rx, ry, band, a0, a1, shrink=sh + 0.00055)
        dt.polygon(pts, fill=(120, 128, 140, 120))
    top = top.filter(ImageFilter.GaussianBlur(band * 0.22))

    for L, a in ((top, 0.85), (layer, 1.0), (seg_line, 0.9), (rim, 0.9)):
        over_paste(img, L.resize((w, h), Image.LANCZOS), a)

    # 断裂后的碎块
    frag = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    df = ImageDraw.Draw(frag)
    rnd = random.Random(41)
    for i in range(26):
        t = math.radians(rnd.uniform(190, 350))
        rr = rnd.uniform(0.965, 1.035)
        x = cx + rx * rr * math.cos(t)
        y = cy + ry * rr * math.sin(t) - rnd.uniform(0, band * 2.2)
        sz = rnd.uniform(0.008, 0.030) * h * S
        df.polygon([(x, y), (x + sz, y + sz * 0.35), (x + sz * 0.7, y + sz),
                    (x - sz * 0.3, y + sz * 0.8), (x - sz * 0.5, y + sz * 0.15)],
                   fill=(34, 36, 41, rnd.randint(150, 240)))
    over_paste(img, frag.resize((w, h), Image.LANCZOS), 1.0)

    # 地平线与远景工业剪影
    sil = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sil)
    dark = (13, 14, 16, 255)
    ds.rectangle([0, horizon * S, w * S, horizon * S + 3 * S], fill=(28, 24, 22, 255))
    # 长条形厂房
    ds.polygon([(w * 0.06 * S, horizon * S), (w * 0.27 * S, horizon * S - 16 * S),
                (w * 0.27 * S, horizon * S), ], fill=dark)
    ds.rectangle([w * 0.75 * S, horizon * S - 26 * S, w * 0.93 * S, horizon * S], fill=dark)
    ds.polygon([(w * 0.93 * S, horizon * S), (w * 0.955 * S, horizon * S - 44 * S),
                (w * 0.965 * S, horizon * S), ], fill=dark)
    # 桅杆/塔架
    rnd = random.Random(9)
    for i in range(11):
        x = w * rnd.uniform(0.02, 0.98)
        ht = h * rnd.uniform(0.03, 0.115)
        bw = max(1.6, w * rnd.uniform(0.0012, 0.0035)) * S
        bend = rnd.uniform(-0.05, 0.05)
        ds.line([(x * S, horizon * S), (x * S + w * bend * S, horizon * S - ht * S)],
                fill=dark, width=int(bw))
        if rnd.random() < 0.7:  # 横撑
            y1 = horizon * S - ht * S * rnd.uniform(0.55, 0.95)
            ds.line([(x * S - w * 0.006 * S, y1), (x * S + w * 0.006 * S, y1)],
                    fill=dark, width=int(bw * 0.8))
    sil = sil.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.5))
    over_paste(img, sil, 1.0)

    # 前景灰原
    plain = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dp = ImageDraw.Draw(plain)
    for i in range(7):
        y0 = horizon + (h - horizon) * (i / 7.0) ** 1.35
        pts = [(x, y0 + math.sin(x / (240 - i * 20) + i * 1.9) * (3 + i * 3.4)) for x in range(0, w + 8, 8)]
        pts += [(w, h), (0, h)]
        sh = 18 - i
        dp.polygon(pts, fill=(sh, sh + 1, sh + 3, 255))
    over_paste(img, plain.filter(ImageFilter.GaussianBlur(1.1)), 0.97)
    # 地面逆光
    img = glow(img, w * 0.60, horizon + h * 0.02, h * 0.10, (64, 38, 24), 0.8, 1.4)

    # 小人 + 提灯
    fg = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dg = ImageDraw.Draw(fg)
    px, py, fh = w * 0.302, horizon + h * 0.034, h * 0.050
    ink = (8, 9, 10, 255)
    dg.ellipse([px - fh * 0.055, py - fh * 1.02, px + fh * 0.055, py - fh * 0.84], fill=ink)
    dg.polygon([(px - fh * 0.078, py - fh * 0.82), (px + fh * 0.078, py - fh * 0.82),
                (px + fh * 0.105, py - fh * 0.18), (px - fh * 0.105, py - fh * 0.18)], fill=ink)
    dg.polygon([(px - fh * 0.095, py - fh * 0.20), (px - fh * 0.014, py - fh * 0.20),
                (px - fh * 0.022, py), (px - fh * 0.082, py)], fill=ink)
    dg.polygon([(px + fh * 0.014, py - fh * 0.20), (px + fh * 0.095, py - fh * 0.20),
                (px + fh * 0.086, py), (px + fh * 0.026, py)], fill=ink)
    over_paste(img, fg, 1.0)
    img = glow(img, px + fh * 0.19, py - fh * 0.44, h * 0.030, (96, 50, 28), 1.0, 1.4)
    img = glow(img, px + fh * 0.19, py - fh * 0.44, h * 0.006, (245, 176, 122), 0.9, 1.2)

    screen_paste(img, dust_layer(w, h, 1600, 23, 0.10), 0.8)
    # 近地扬尘
    haze = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(haze).rectangle([0, horizon - h * 0.02, w, horizon + h * 0.13],
                                   fill=(148, 116, 92, 40))
    screen_paste(img, haze.filter(ImageFilter.GaussianBlur(h * 0.03)), 0.9)

    img = vignette(img, 0.55, 1.45)
    img = grain(img, 5.2, 1.5)
    finish(img, "hero-ring.jpg", 88)

    ci = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")
    cw, ch = ci.size
    th = int(cw / 1.91)
    top = int(ch * 0.28)
    ci.crop((0, top, cw, min(ch, top + th))).resize((1200, 630), Image.LANCZOS).save(
        os.path.join(OUT, "og-cover.jpg"), quality=86, optimize=True, progressive=True)
    print("saved og-cover.jpg")


# ---------------- 2. 图版：环体断面 ----------------
def plate_ring(w=1600, h=1200):
    img = vgrad(h, w, [(0, (12, 13, 16)), (0.45, (18, 20, 24)), (0.62, (30, 24, 22)), (0.72, (13, 14, 17)), (1, (9, 10, 12))])
    img = glow(img, w * 0.30, h * 0.55, h * 0.75, (30, 18, 14), 1.0, 1.7)
    S = 2
    layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # 两条斜向结构带，中间露出余烬缝隙
    d.polygon([(-0.1 * w * S, 0.10 * h * S), (1.1 * w * S, 0.38 * h * S),
               (1.1 * w * S, 0.62 * h * S), (-0.1 * w * S, 0.34 * h * S)], fill=(27, 29, 34, 255))
    d.polygon([(-0.1 * w * S, 0.60 * h * S), (1.1 * w * S, 0.88 * h * S),
               (1.1 * w * S, 1.05 * h * S), (-0.1 * w * S, 0.77 * h * S)], fill=(24, 26, 30, 255))
    # 结构细节：等距铆钉与分格线
    rnd = random.Random(17)
    for k in range(26):
        x = -0.05 * w * S + k * 0.048 * w * S
        d.line([(x, 0.10 * h * S + x * 0.233), (x, 0.34 * h * S + x * 0.233)], fill=(36, 38, 44, 255), width=3)
        d.line([(x, 0.60 * h * S + x * 0.233), (x, 0.77 * h * S + x * 0.233)], fill=(32, 34, 40, 255), width=3)
    over_paste(img, layer.resize((w, h), Image.LANCZOS), 1.0)
    # 缝隙里的光源
    seam = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ds = ImageDraw.Draw(seam)
    ds.polygon([(-0.1 * w, 0.355 * h), (1.1 * w, 0.625 * h), (1.1 * w, 0.655 * h), (-0.1 * w, 0.385 * h)],
               fill=(238, 128, 74, 235))
    seam_b = seam.filter(ImageFilter.GaussianBlur(w * 0.02))
    screen_paste(img, seam_b, 1.0)
    over_paste(img, seam, 0.9)
    img = glow(img, w * 0.5, h * 0.52, h * 0.5, (52, 26, 16), 0.8, 1.5)
    screen_paste(img, dust_layer(w, h, 700, 61, 0.0), 0.5)
    img = vignette(img, 0.6, 1.4)
    img = grain(img, 6.0, 1.8)
    finish(img, "plate-ring.jpg", 87)


# ---------------- 3. 图版：地平线 ----------------
def plate_horizon(w=2000, h=1050):
    horizon = int(h * 0.60)
    img = vgrad(h, w, [(0, (10, 11, 13)), (0.34, (20, 22, 26)), (0.55, (48, 37, 30)),
                       (0.598, (92, 56, 36)), (0.615, (30, 24, 22)), (0.75, (15, 16, 18)), (1, (10, 11, 13))])
    img = glow(img, w * 0.22, horizon - h * 0.01, h * 0.50, (58, 32, 20), 1.0, 1.7)
    img = glow(img, w * 0.22, horizon, h * 0.06, (170, 92, 54), 0.8, 1.4)
    # 细碎的远处桅杆
    S = 2
    sil = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sil)
    dark = (11, 12, 14, 255)
    rnd = random.Random(77)
    for i in range(20):
        x = w * rnd.uniform(0.0, 1.0)
        ht = h * rnd.uniform(0.04, 0.20)
        ds.line([(x * S, horizon * S), (x * S + rnd.uniform(-6, 6) * S, horizon * S - ht * S)],
                fill=dark, width=int(max(2, rnd.uniform(2, 5)) * S))
    ds.rectangle([0, horizon * S, w * S, h * S], fill=(13, 14, 16, 255))
    over_paste(img, sil.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6)), 1.0)
    # 地面浅色带
    band = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(band).rectangle([0, horizon + 2, w, h], fill=(20, 21, 24, 255))
    over_paste(img, band.filter(ImageFilter.GaussianBlur(6)), 0.9)
    img = glow(img, w * 0.22, horizon + h * 0.01, h * 0.16, (48, 28, 18), 0.7, 1.4)
    screen_paste(img, dust_layer(w, h, 900, 91, 0.25), 0.75)
    img = vignette(img, 0.55, 1.5)
    img = grain(img, 5.5, 1.6)
    finish(img, "plate-horizon.jpg", 88)


# ---------------- 3.5 图版：信号回波 ----------------
def plate_echo(w=1400, h=1400):
    """同心回波：地表中继灯向外辐射的信号圈"""
    img = vgrad(h, w, [(0, (13, 14, 17)), (0.45, (17, 18, 22)), (0.70, (26, 21, 19)), (1, (9, 10, 12))])
    cx, cy = w * 0.30, h * 0.60
    img = glow(img, cx, cy, h * 0.55, (34, 19, 13), 1.0, 1.7)
    S = 2
    layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i in range(9):
        r = w * (0.16 + i * 0.115)
        a = int(215 - i * 21)
        width = max(2, int((w * 0.006) * S * (1 - i * 0.07)))
        d.arc([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
              188, 352, fill=(228, 71, 31, a), width=width)
    # 次级回波（更冷的描线，制造层次）
    for i in range(5):
        r = w * (0.22 + i * 0.155)
        d.arc([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
              196, 344, fill=(150, 152, 158, 42), width=max(1, int(2 * S)))
    sharp = layer.resize((w, h), Image.LANCZOS)
    screen_paste(img, sharp.filter(ImageFilter.GaussianBlur(w * 0.014)), 0.85)
    over_paste(img, sharp, 0.9)
    img = glow(img, cx, cy, h * 0.030, (255, 168, 112), 0.9, 1.2)
    img = glow(img, cx, cy, h * 0.007, (255, 214, 178), 0.9, 1.1)
    screen_paste(img, dust_layer(w, h, 800, 131, 0.0), 0.55)
    img = vignette(img, 0.62, 1.4)
    img = grain(img, 6.0, 1.8)
    finish(img, "plate-echo.jpg", 88)


# ---------------- 4. 图版：碎裂 ----------------
def plate_glass(w=1200, h=1200):
    img = vgrad(h, w, [(0, (15, 16, 19)), (0.5, (11, 12, 14)), (1, (8, 9, 10))])
    cx, cy = w * 0.46, h * 0.44
    img = glow(img, cx, cy, h * 0.30, (40, 20, 13), 0.95, 1.7)
    S = 2
    layer = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rnd = random.Random(5)

    def branch(x, y, ang, length, depth):
        pts = [(x, y)]
        while length > 6:
            ang += rnd.uniform(-0.55, 0.55)
            nx, ny = x + math.cos(ang) * length, y + math.sin(ang) * length
            pts.append((nx, ny))
            if depth < 3 and rnd.random() < 0.22:
                branch(nx, ny, ang + rnd.choice([-1, 1]) * rnd.uniform(0.5, 1.1),
                       length * rnd.uniform(0.4, 0.75), depth + 1)
            x, y = nx, ny
            length *= rnd.uniform(0.72, 0.94)
        a = int(rnd.uniform(120, 235))
        d.line([(p[0] * S, p[1] * S) for p in pts], fill=(226, 118, 76, a),
               width=int(rnd.choice([1, 1, 2]) * S), joint="curve")

    for i in range(11):
        branch(cx, cy, rnd.uniform(0, math.tau), rnd.uniform(70, 150), 0)
    sharp = layer.resize((w, h), Image.LANCZOS)
    over_paste(img, sharp, 1.0)
    screen_paste(img, sharp.filter(ImageFilter.GaussianBlur(w * 0.010)), 0.95)
    img = glow(img, cx, cy, h * 0.022, (255, 190, 150), 0.9, 1.2)
    img = vignette(img, 0.6, 1.4)
    img = grain(img, 6.5, 1.9)
    finish(img, "plate-glass.jpg", 87)


# ---------------- 5. 阵营徽记 ----------------
def sigils():
    for idx, name in enumerate(["bar", "triangle", "arcs", "hook"]):
        w = h = 720
        plate = vgrad(h, w, [(0, (19, 21, 25)), (0.6, (13, 14, 17)), (1, (10, 11, 13))])
        plate = glow(plate, w * 0.5, h * 0.42, h * 0.5, (26, 20, 18), 0.7, 1.8)
        layer = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        c, R = (w, h), w * 0.62
        dim, hot = (150, 146, 138, 205), (228, 71, 31, 255)
        if name == "bar":
            d.ellipse([c[0] - R, c[1] - R, c[0] + R, c[1] + R], outline=dim, width=5)
            d.line([(c[0], c[1] - R), (c[0], c[1] + R)], fill=hot, width=9)
            d.line([(c[0] - R * 0.44, c[1]), (c[0] + R * 0.44, c[1])], fill=dim, width=5)
        elif name == "triangle":
            d.ellipse([c[0] - R, c[1] - R, c[0] + R, c[1] + R], outline=dim, width=5)
            t = R * 0.72
            d.polygon([(c[0], c[1] - t), (c[0] + t * 0.9, c[1] + t * 0.6), (c[0] - t * 0.9, c[1] + t * 0.6)],
                      outline=hot, width=9)
        elif name == "arcs":
            for i, r in enumerate([R * 0.9, R * 0.66, R * 0.42]):
                d.arc([c[0] - r, c[1] - r, c[0] + r, c[1] + r], 200 + i * 8, 340 - i * 8,
                      fill=(dim if i != 1 else hot), width=9 if i == 1 else 5)
        else:
            d.ellipse([c[0] - R, c[1] - R, c[0] + R, c[1] + R], outline=dim, width=5)
            d.line([(c[0] - R * 0.62, c[1] - R * 0.30), (c[0], c[1] + R * 0.34)], fill=hot, width=9)
            d.line([(c[0] + R * 0.62, c[1] - R * 0.30), (c[0], c[1] + R * 0.34)], fill=dim, width=5)
        layer = layer.resize((w, h), Image.LANCZOS)
        over_paste(plate, layer, 1.0)
        screen_paste(plate, layer.filter(ImageFilter.GaussianBlur(w * 0.018)), 0.6)
        plate = vignette(plate, 0.5, 1.5)
        plate = grain(plate, 6.0, 1.6)
        finish(plate, f"sigil-{idx + 1}.jpg", 88)


if __name__ == "__main__":
    import sys
    only = sys.argv[1:] or ["hero", "ring", "horizon", "echo", "glass", "sigils"]
    if "hero" in only:
        hero()
    if "ring" in only:
        plate_ring()
    if "horizon" in only:
        plate_horizon()
    if "echo" in only:
        plate_echo()
    if "glass" in only:
        plate_glass()
    if "sigils" in only:
        sigils()
    print("ALL DONE")
