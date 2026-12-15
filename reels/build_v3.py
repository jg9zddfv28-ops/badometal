#!/usr/bin/env python3
"""BADO METAL — 'pro' Reel v3: graded footage, dynamic transitions, kinetic typography,
light leaks, flashes, sparks, music + SFX.
usage: build_v3.py UPSCALED.mp4 MUSIC.mp3(or -) OUT.mp4
UPSCALED timeline (1080x1920): A 0.0-3.2 finished | B1..B5 3.2-9.7 (1.3s each) | C 9.7-13.7 finished pan | D 13.7-17.2
"""
import os, sys, math, random, subprocess, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC, MUSIC, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/home/user/badometal"
FD = "/tmp/claude-0/s/185262514618/scratchpad/fonts"
SFX = f"{HERE}/sfx"
WORK = f"{HERE}/work"; os.makedirs(WORK, exist_ok=True)
W, H, FPS = 1080, 1920, 30
COPPER = (214, 110, 60); CREAM = (240, 234, 226); DARK = (24, 26, 32)

# ---------------------------------------------------------------- timeline
# (name, src_start, dur, zoom_from, zoom_to, delogo, speed)
SEGS = [("A", 0.10, 3.0, 1.00, 1.10, True, 1.0)]
for i in range(5):
    z = (1.12, 1.00) if i % 2 == 0 else (1.00, 1.12)
    SEGS.append((f"B{i+1}", 3.2 + i * 1.3 + 0.05, 1.1, *z, False, 1.0))
SEGS.append(("C", 9.75, 3.9, 1.00, 1.09, True, 1.0))
SEGS.append(("D", 13.75, 4.2, 1.05, 1.12, True, 0.8))   # slowed, blurred end bg
TRANS = ["zoomin", "smoothleft", "smoothright", "smoothleft", "smoothright", "zoomin", "fade"]
TDUR = [0.25, 0.18, 0.18, 0.18, 0.18, 0.25, 0.35]
starts = [0.0]
for i in range(1, len(SEGS)):
    starts.append(starts[-1] + SEGS[i - 1][2] - TDUR[i - 1])
TOTAL = starts[-1] + SEGS[-1][2]
S = {s[0]: st for s, st in zip(SEGS, starts)}       # segment start on output timeline
CUT = {s[0]: st + (TDUR[i - 1] / 2 if i else 0) for i, (s, st) in enumerate(zip(SEGS, starts))}  # mid-transition
print("timeline", {k: round(v, 2) for k, v in S.items()}, "total", round(TOTAL, 2))

# ---------------------------------------------------------------- 1) graded base video
GRADE = ("eq=contrast=1.10:saturation=1.18:gamma=0.97:brightness=-0.01,"
         "colorbalance=rs=-0.05:gs=-0.01:bs=0.06:rm=0.02:bm=-0.02:rh=0.06:gh=0.02:bh=-0.05,"
         "vignette=angle=PI/4.5")
k = 1.5  # delogo coords were measured at 720 wide
DELOGO = f"delogo=x={int(125*k)}:y={int(190*k)}:w={int(470*k)}:h={int(50*k)}"
ins, fc = [], []
for j, (name, ss, d, z0, z1, dl, sp) in enumerate(SEGS):
    src_len = d * sp + 0.05
    ins += ["-ss", f"{ss:.3f}", "-t", f"{src_len:.3f}", "-i", SRC]
    chain = [DELOGO] if dl else []
    chain += [f"setpts=PTS/{sp}" if sp != 1 else "setpts=PTS-STARTPTS", f"fps={FPS}",
              f"scale=w='{W}*({z0}+({z1}-{z0})*t/{d})':h='{H}*({z0}+({z1}-{z0})*t/{d})':eval=frame:flags=bicubic",
              f"crop={W}:{H}", GRADE]
    if name == "D":
        chain += ["boxblur=20:2", "eq=brightness=-0.20:saturation=0.8"]
    chain += [f"trim=0:{d}", "setpts=PTS-STARTPTS", "format=yuv420p", "setsar=1"]
    fc.append(f"[{j}:v]{','.join(chain)}[s{j}]")
prev = "[s0]"; off = 0.0
for i in range(1, len(SEGS)):
    off = starts[i]
    fc.append(f"{prev}[s{i}]xfade=transition={TRANS[i-1]}:duration={TDUR[i-1]}:offset={off:.3f}[x{i}]")
    prev = f"[x{i}]"
fc.append(f"{prev}noise=alls=5:allf=t,format=yuv420p[v]")
BASE = f"{WORK}/base.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "[v]",
                "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-r", str(FPS), BASE], check=True)
print("base ok")

# ---------------------------------------------------------------- 2) overlay helpers
def font(w, size): return ImageFont.truetype(f"{FD}/BarlowCondensed-{w}.ttf", size)
_cache = {}
def text_img(txt, w, size, color, shadow=True, stroke=0, stroke_color=None, track=0):
    key = (txt, w, size, color, shadow, stroke, stroke_color, track)
    if key in _cache: return _cache[key]
    f = font(w, size)
    # tracking: draw char by char
    widths = [f.getlength(c) for c in txt]
    tw = int(sum(widths) + track * (len(txt) - 1)) + 2 * stroke
    asc, desc = f.getmetrics()
    th = asc + desc + 2 * stroke
    pad = 24
    im = Image.new("RGBA", (tw + 2 * pad, th + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    def draw_at(dr, col, sw=0, scol=None):
        x = pad + stroke
        for c, cw in zip(txt, widths):
            dr.text((x, pad + stroke), c, font=f, fill=col, stroke_width=sw, stroke_fill=scol)
            x += cw + track
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        draw_at(ImageDraw.Draw(sh), (0, 0, 0, 170), stroke, (0, 0, 0, 170))
        sh = sh.filter(ImageFilter.GaussianBlur(8))
        im.alpha_composite(sh, (0, 5))
    if stroke and color is None:
        draw_at(d, (0, 0, 0, 0), stroke, stroke_color)
    else:
        draw_at(d, color + (255,) if len(color) == 3 else color, stroke, stroke_color)
    _cache[key] = (im, pad)
    return im, pad

def fit_size(txt, w, maxw, start):
    s = start
    while font(w, s).getlength(txt) > maxw and s > 40: s -= 2
    return s

clamp = lambda x: max(0.0, min(1.0, x))
def e_out_expo(x): x = clamp(x); return 1 if x >= 1 else 1 - 2 ** (-10 * x)
def e_out_back(x, s=1.9): x = clamp(x) - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def e_out_cubic(x): x = clamp(x); return 1 - (1 - x) ** 3

def reveal(cv, item, x, y, t, t0, dur=0.5, out_t=None):
    """text rises from behind an invisible mask line (bottom of its box)."""
    im, pad = item
    p = e_out_expo((t - t0) / dur)
    if p <= 0: return
    a = 1.0
    if out_t is not None and t > out_t:
        a = 1 - clamp((t - out_t) / 0.25)
        if a <= 0: return
    w, h = im.size
    dy = int((1 - p) * (h - pad))
    part = im.crop((0, 0, w, h - dy))
    if a < 1:
        arr = np.array(part); arr[..., 3] = (arr[..., 3] * a).astype(np.uint8); part = Image.fromarray(arr)
    cv.alpha_composite(part, (int(x - pad), int(y - pad + dy)))

def paste_alpha(cv, im, x, y, a):
    if a <= 0: return
    if a < 1:
        arr = np.array(im); arr[..., 3] = (arr[..., 3] * a).astype(np.uint8); im = Image.fromarray(arr)
    cv.alpha_composite(im, (int(x), int(y)))

def paste_scaled(cv, im, cx, cy, sc, a):
    if sc <= 0.01 or a <= 0: return
    w, h = im.size
    r = im.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.LANCZOS)
    paste_alpha(cv, r, cx - r.size[0] / 2, cy - r.size[1] / 2, a)

# pre-rendered assets
def vgrad(h, a0, a1):
    g = np.zeros((h, W, 4), np.uint8); g[..., :3] = DARK
    g[..., 3] = np.linspace(a0, a1, h)[:, None].astype(np.uint8)
    return Image.fromarray(g)
TOP = vgrad(1000, 215, 0)
BOT = vgrad(1100, 0, 225)

def radial(size, color, amax):
    yy, xx = np.mgrid[0:size, 0:size]
    r = np.sqrt((xx - size / 2) ** 2 + (yy - size / 2) ** 2) / (size / 2)
    a = (np.clip(1 - r, 0, 1) ** 2.2 * amax).astype(np.uint8)
    g = np.zeros((size, size, 4), np.uint8); g[..., :3] = color; g[..., 3] = a
    return Image.fromarray(g)
LEAK = radial(1500, (255, 140, 60), 120)
LEAK2 = radial(1100, (255, 200, 120), 80)
GLOW = radial(700, COPPER, 150)
WHITE = Image.new("RGBA", (W, H), (255, 255, 255, 255))

logo = Image.open(f"{REPO}/logo.png").convert("RGBA").resize((330, 330), Image.LANCZOS)
mask = Image.new("L", logo.size, 0); ImageDraw.Draw(mask).ellipse((0, 0, 329, 329), fill=255)
logo.putalpha(Image.fromarray(np.minimum(np.array(logo.split()[3]), np.array(mask))))
ring = Image.new("RGBA", (380, 380), (0, 0, 0, 0)); ImageDraw.Draw(ring).ellipse((4, 4, 375, 375), outline=COPPER + (255,), width=6)

def pill(txt, size, fg, bg, padx=34, pady=16):
    f = font("Bold", size); tw = f.getlength(txt); asc, desc = f.getmetrics()
    w, h = int(tw + 2 * padx), int(asc + desc + 2 * pady)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=bg)
    d.text((padx, pady - 2), txt, font=f, fill=fg)
    return im

def check_badge(size):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((0, 0, size - 1, size - 1), fill=COPPER + (255,))
    s = size
    d.line([(s * .27, s * .52), (s * .44, s * .69), (s * .74, s * .33)], fill=CREAM + (255,), width=int(s * .1), joint="curve")
    return im

# sparks (deterministic)
class Sparks:
    def __init__(self, t0, x, y, n=70, seed=1, spread=(0, 2 * math.pi), spd=(600, 1500)):
        rnd = random.Random(seed); self.t0 = t0; self.p = []
        for _ in range(n):
            ang = rnd.uniform(*spread); v = rnd.uniform(*spd)
            self.p.append((x, y, v * math.cos(ang), v * math.sin(ang) - 300, rnd.uniform(0.45, 1.1),
                           rnd.choice([(255, 190, 90), (255, 140, 50), (255, 230, 170), COPPER])))
    def draw(self, d, t):
        dt = t - self.t0
        if dt < 0 or dt > 1.2: return
        for x, y, vx, vy, life, col in self.p:
            if dt > life: continue
            a = 1 - dt / life
            px, py = x + vx * dt, y + vy * dt + 1400 * dt * dt
            tx, ty = px - vx * 0.025, py - (vy + 2800 * dt) * 0.025
            d.line([(tx, ty), (px, py)], fill=col + (int(255 * a),), width=4)

SPARKS = []

# ---------------------------------------------------------------- 3) scene overlays
A0, D0, C0 = S["A"], S["D"], S["C"]
B0 = [S[f"B{i}"] for i in range(1, 6)]
STAMP_T = C0 + 1.35
LOGO_T = D0 + 0.25
SPARKS.append(Sparks(STAMP_T + 0.05, 540, 960, n=60, seed=3, spd=(700, 1600)))
SPARKS.append(Sparks(LOGO_T + 0.15, 540, 520, n=90, seed=7, spd=(800, 1900)))

HOOK = ["ÇATI YAPTIRACAKSANIZ", "BUNU İZLEMEDEN", "KARAR VERMEYİN"]
hs = min(fit_size(h_, "Bold", 940, 150) for h_ in HOOK)
hook_items = [text_img(HOOK[0], "Bold", hs, CREAM), text_img(HOOK[1], "Bold", hs, CREAM),
              text_img(HOOK[2], "Bold", int(hs * 1.08), COPPER)]
hook_tag = pill("ESENYURT · KİREMİT ÇATI PROJEMİZ", 40, DARK + (255,), CREAM + (235,))
STEPS = ["ÇELİK İSKELET", "OSB KAPLAMA", "SU YALITIMI", "MEMBRAN + ÇITA", "KİREMİT DÖŞEME"]
num_items = [text_img(f"0{i+1}", "Bold", 300, None, shadow=False, stroke=7, stroke_color=COPPER + (255,)) for i in range(5)]
step_items = [text_img(s, "Bold", fit_size(s, "Bold", 900, 130), CREAM) for s in STEPS]
team_tag = pill("KENDİ EKİBİMİZLE", 42, DARK + (255,), COPPER + (255,))
c_items = [text_img("5 AŞAMA", "Bold", 170, CREAM), text_img("TEK EKİP", "Bold", 170, CREAM)]
stamp_txt = "PROJE TESLİM EDİLDİ"
st_size = fit_size(stamp_txt, "Bold", 760, 120)
stamp = Image.new("RGBA", (980, 230), (0, 0, 0, 0))
sd = ImageDraw.Draw(stamp)
sd.rounded_rectangle((10, 10, 969, 219), radius=26, fill=(24, 26, 32, 225), outline=COPPER + (255,), width=6)
badge = check_badge(140); stamp.alpha_composite(badge, (40, 45))
ft = font("Bold", st_size); asc, desc = ft.getmetrics()
sd.text((205, 115 - (asc + desc) // 2 - 4), stamp_txt, font=ft, fill=CREAM)
d_items = dict(
    brand=text_img("BADO METAL", "Bold", 170, CREAM, track=6),
    sub=text_img("Sıradaki çatı sizinki olsun", "SemiBold", 66, CREAM),
    phone=text_img("0538 274 93 91", "Bold", 150, CREAM),
    foot=text_img("Esenyurt · İstanbul   |   @badometal", "Medium", 52, CREAM))
wa = pill("ÜCRETSİZ KEŞİF · WHATSAPP", 54, DARK + (255,), COPPER + (255,))

def centered_x(item): return (W - (item[0].size[0] - 2 * item[1])) / 2

def frame(t):
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # ---- A: hook
    if t < B0[0] + 0.1:
        a = 1 - clamp((t - (B0[0] - 0.1)) / 0.2)
        paste_alpha(cv, TOP, 0, 0, a)
        lx = W * (-0.4 + 1.2 * e_out_cubic(t / 3.0))
        paste_alpha(cv, LEAK, lx - 750, -500, 0.9 * a)
        y = 300
        for i, it in enumerate(hook_items):
            reveal(cv, it, centered_x(it), y, t, 0.15 + i * 0.28, 0.55, out_t=B0[0] - 0.2)
            y += it[0].size[1] - 2 * it[1] + 8
        # underline draw-on
        p = e_out_expo((t - 1.0) / 0.6) * a
        if p > 0:
            lw = int(560 * p); d = ImageDraw.Draw(cv)
            d.rectangle(((W - lw) // 2, y + 18, (W + lw) // 2, y + 28), fill=COPPER + (int(255 * a),))
        paste_alpha(cv, hook_tag, (W - hook_tag.size[0]) / 2, y + 70, clamp((t - 1.3) / 0.3) * a)
    # ---- B: process steps
    if B0[0] - 0.1 <= t < C0 + 0.1:
        a = clamp((t - (B0[0] - 0.1)) / 0.2) * (1 - clamp((t - (C0 - 0.1)) / 0.2))
        paste_alpha(cv, TOP, 0, 0, a)
        paste_alpha(cv, team_tag, 80, 250, a * clamp((t - B0[0]) / 0.2))
        i = max(j for j in range(5) if t >= B0[j] - 0.1)
        st = B0[i]
        # progress bar
        d = ImageDraw.Draw(cv)
        for j in range(5):
            x0 = 80 + j * 186
            d.rectangle((x0, 220, x0 + 172, 228), fill=(255, 255, 255, int(80 * a)))
            fill = 1.0 if j < i else (e_out_cubic((t - st) / 0.5) if j == i else 0)
            if fill > 0: d.rectangle((x0, 220, x0 + int(172 * fill), 228), fill=COPPER + (int(255 * a),))
        reveal(cv, num_items[i], 70, 300, t, st, 0.4, out_t=st + 1.0 if i < 4 else C0 - 0.15)
        reveal(cv, step_items[i], 84, 600, t, st + 0.08, 0.4, out_t=st + 1.0 if i < 4 else C0 - 0.15)
    # ---- C: numbers + stamp
    if C0 - 0.05 <= t < D0 + 0.2:
        a = clamp((t - C0 + 0.05) / 0.2) * (1 - clamp((t - (D0 - 0.05)) / 0.25))
        paste_alpha(cv, TOP, 0, 0, a)
        reveal(cv, c_items[0], 80, 280, t, C0 + 0.15, 0.5, out_t=D0 - 0.2)
        reveal(cv, c_items[1], 80, 460, t, C0 + 0.45, 0.5, out_t=D0 - 0.2)
        p = (t - STAMP_T) / 0.35
        if p > 0:
            sc = 1.6 - 0.6 * e_out_back(p, 1.4)
            paste_scaled(cv, stamp, W / 2, 960, sc, clamp(p * 2) * a)
        paste_alpha(cv, LEAK2, W * 0.9 - 550 - 500 * e_out_cubic((t - C0) / 4), 300, 0.7 * a)
    # ---- D: end card
    if t >= D0 - 0.1:
        a = clamp((t - (D0 - 0.1)) / 0.25)
        p = (t - LOGO_T) / 0.45
        paste_scaled(cv, GLOW, W / 2, 520, 0.6 + 0.5 * e_out_cubic(p), clamp(p) * 0.9 * a)
        paste_scaled(cv, ring, W / 2, 520, 0.7 + 0.35 * e_out_cubic(p), clamp(p * 1.5) * (1 - 0.5 * clamp(p - 0.6)))
        paste_scaled(cv, logo, W / 2, 520, e_out_back(p, 1.7), clamp(p * 3))
        reveal(cv, d_items["sub"], centered_x(d_items["sub"]), 770, t, LOGO_T + 0.35, 0.5)
        reveal(cv, d_items["brand"], centered_x(d_items["brand"]), 850, t, LOGO_T + 0.5, 0.55)
        pl = e_out_expo((t - (LOGO_T + 0.8)) / 0.6)
        if pl > 0:
            lw = int(620 * pl); ImageDraw.Draw(cv).rectangle(((W - lw) // 2, 1065, (W + lw) // 2, 1073), fill=COPPER + (255,))
        pw = (t - (LOGO_T + 0.95)) / 0.4
        if pw > 0:
            pulse = 1 + 0.035 * math.sin(max(0, t - LOGO_T - 1.4) * 2 * math.pi * 1.6) * clamp(t - LOGO_T - 1.4)
            paste_scaled(cv, wa, W / 2, 1150, e_out_back(pw, 1.5) * pulse, clamp(pw * 2))
        reveal(cv, d_items["phone"], centered_x(d_items["phone"]), 1225, t, LOGO_T + 1.1, 0.55)
        reveal(cv, d_items["foot"], centered_x(d_items["foot"]), 1430, t, LOGO_T + 1.35, 0.5)
        lx = -700 + 1800 * e_out_cubic((t - D0) / 4.0)
        paste_alpha(cv, LEAK, lx - 300, 1100, 0.6 * a)
    # ---- sparks
    d = ImageDraw.Draw(cv)
    for s in SPARKS: s.draw(d, t)
    # ---- flashes on impacts
    for tc, amp, dur in [(CUT["B1"], 0.85, 0.28), (STAMP_T + 0.05, 0.45, 0.22), (LOGO_T + 0.1, 0.5, 0.3), (CUT["C"], 0.5, 0.22)]:
        x = (t - tc) / dur
        if 0 <= x <= 1: paste_alpha(cv, WHITE, 0, 0, amp * (1 - x) ** 2)
    # ---- final fade
    if t > TOTAL - 0.4:
        blk = Image.new("RGBA", (W, H), (0, 0, 0, int(255 * clamp((t - (TOTAL - 0.4)) / 0.4))))
        cv.alpha_composite(blk)
    return cv

# ---------------------------------------------------------------- 4) audio
SFX_EVENTS = [("boom.wav", CUT["B1"] - 0.05, 1.0)]
SFX_EVENTS += [("whoosh1.wav" if i % 2 else "whoosh2.wav", CUT[f"B{i+1}"] - 0.15, 0.9) for i in range(1, 5)]
SFX_EVENTS += [("whoosh2.wav", CUT["B1"] - 0.2, 0.8), ("whoosh1.wav", CUT["C"] - 0.15, 0.9),
               ("metal.wav", STAMP_T + 0.05, 1.0), ("boom.wav", LOGO_T + 0.05, 0.8),
               ("metal.wav", B0[0] + 0.05, 0.6)]
AUD = f"{WORK}/audio.wav"
a_in, a_fc, labels = [], [], []
n = 0
if MUSIC != "-":
    a_in += ["-i", MUSIC]
    MOFF = float(os.environ.get("MOFF", "0")) - (CUT["B1"] - 2.84)
    a_fc.append(f"[0:a]atrim={MOFF:.3f}:{MOFF+TOTAL:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.3,afade=t=out:st={TOTAL-1.2:.3f}:d=1.2,volume=0.85[m]")
    labels.append("[m]"); n = 1
for j, (f, at, vol) in enumerate(SFX_EVENTS):
    a_in += ["-i", f"{SFX}/{f}"]
    ms = max(0, int(at * 1000))
    a_fc.append(f"[{n+j}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={vol},adelay={ms}|{ms}[e{j}]")
    labels.append(f"[e{j}]")
a_fc.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,atrim=0:{TOTAL:.3f},"
            f"alimiter=limit=0.92,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
subprocess.run(["ffmpeg", "-v", "error", "-y", *a_in, "-filter_complex", ";".join(a_fc), "-map", "[a]",
                "-ar", "44100", "-ac", "2", AUD], check=True)
print("audio ok")

# ---------------------------------------------------------------- 5) composite
nfr = int(round(TOTAL * FPS))
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", BASE,
                      "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                      "-i", AUD,
                      "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]",
                      "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-profile:v", "high", "-crf", "17",
                      "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                      "-t", f"{TOTAL:.3f}", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for fi in range(nfr):
    p.stdin.write(frame(fi / FPS).tobytes())
p.stdin.close(); p.wait()
if p.returncode: sys.exit("composite failed")
json.dump({"S": S, "CUT": CUT, "STAMP_T": STAMP_T, "LOGO_T": LOGO_T, "TOTAL": TOTAL}, open(f"{WORK}/times.json", "w"))
print(f"OK {OUT} {TOTAL:.2f}s")
