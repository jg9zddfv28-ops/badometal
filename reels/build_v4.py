#!/usr/bin/env python3
"""BADO METAL — cinematic commercial film cut (v4).
usage: build_v4.py UPSCALED.mp4 MUSIC.mp3(or -) OUT.mp4   [env MOFF = music start offset]
UPSCALED timeline (1080x1920): A 0.0-3.2 finished | B1..B5 3.2-9.7 (1.3s each) | C 9.7-13.7 finished pan | D 13.7-17.2
"""
import os, sys, math, subprocess, json
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC, MUSIC, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/home/user/badometal"
FD = "/tmp/claude-0/s/185262514618/scratchpad/fonts"
SFX = f"{HERE}/sfx"
WORK = f"{HERE}/work4"; os.makedirs(WORK, exist_ok=True)
W, H, FPS = 1080, 1920, 30
BAR = 150                                   # cinema bars (top/bottom)
COPPER = (205, 120, 70); CREAM = (238, 232, 222)

# ------------------------------------------------------------ timeline
# name, src_start, src_len, speed(<1 = slow-mo), zoom_from, zoom_to, delogo
SEGS = [("A", 0.10, 3.05, 0.70, 1.00, 1.07, True)]
for i in range(5):
    SEGS.append((f"B{i+1}", 3.2 + i * 1.3 + 0.05, 1.2, 0.75, 1.04, 1.00, False))
SEGS.append(("C", 9.75, 3.9, 0.70, 1.00, 1.06, True))
DUR = [s[2] / s[3] for s in SEGS]
END_CARD = 4.2
TRANS = ["fade", "fade", "fade", "fade", "fade", "fadeblack"]
TDUR = [0.6, 0.4, 0.4, 0.4, 0.4, 0.7]
starts = [0.0]
for i in range(1, len(SEGS)):
    starts.append(starts[-1] + DUR[i - 1] - TDUR[i - 1])
FOOT_END = starts[-1] + DUR[-1]
D0 = FOOT_END - 0.9                           # end card begins while C fades to black
TOTAL = D0 + END_CARD
S = {s[0]: st for s, st in zip(SEGS, starts)}
print("timeline", {k: round(v, 2) for k, v in S.items()}, "end", round(D0, 2), "total", round(TOTAL, 2))

# ------------------------------------------------------------ 1) graded slow-mo footage
GRADE = ("curves=master='0/0.035 0.25/0.22 0.5/0.50 0.75/0.79 1/0.97',"
         "colorbalance=rs=-0.06:gs=-0.01:bs=0.07:rm=0.02:bm=-0.02:rh=0.07:gh=0.02:bh=-0.06,"
         "eq=saturation=0.92:contrast=1.04,vignette=angle=PI/4")
DELOGO = "delogo=x=187:y=285:w=705:h=75"

def render_seg(j):
    name, ss, ln, sp, z0, z1, dl = SEGS[j]
    d = DUR[j]
    chain = [DELOGO] if dl else []
    chain += [f"setpts=(PTS-STARTPTS)/{sp}",
              f"minterpolate=fps={FPS}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
              f"scale=w='{W}*({z0}+({z1}-{z0})*t/{d})':h='{H}*({z0}+({z1}-{z0})*t/{d})':eval=frame:flags=bicubic",
              f"crop={W}:{H}", GRADE, f"trim=0:{d:.3f}", "setpts=PTS-STARTPTS", "format=yuv420p", "setsar=1"]
    out = f"{WORK}/{name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{ln:.3f}", "-i", SRC,
                    "-vf", ",".join(chain), "-an", "-r", str(FPS), "-c:v", "libx264", "-crf", "13",
                    "-preset", "fast", "-threads", "2", out], check=True)
    return out

if not os.environ.get("SKIP_SEGS"):
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(render_seg, range(len(SEGS))))
print("segments ok")

ins, fc = [], []
for j, s in enumerate(SEGS):
    ins += ["-i", f"{WORK}/{s[0]}.mp4"]
prev = "[0:v]"
for i in range(1, len(SEGS)):
    fc.append(f"{prev}[{i}:v]xfade=transition={TRANS[i-1]}:duration={TDUR[i-1]}:offset={starts[i]:.3f}[x{i}]")
    prev = f"[x{i}]"
fc.append(f"{prev}tpad=stop_mode=add:stop_duration={TOTAL-FOOT_END+0.1:.3f}:color=black,"
          f"trim=0:{TOTAL:.3f},noise=alls=7:allf=t,format=yuv420p[v]")
BASE = f"{WORK}/base.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "[v]",
                "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-r", str(FPS), BASE], check=True)
print("base ok")

# ------------------------------------------------------------ 2) typography + light layer
def font(w, size): return ImageFont.truetype(f"{FD}/BarlowCondensed-{w}.ttf", size)
clamp = lambda x: max(0.0, min(1.0, x))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)                # smoothstep
def e_out(x): x = clamp(x); return 1 - (1 - x) ** 3

def text_img(txt, w, size, color, track=0.0):
    f = font(w, size)
    tr = track * size
    widths = [f.getlength(c) for c in txt]
    tw = int(sum(widths) + tr * (len(txt) - 1))
    asc, desc = f.getmetrics(); pad = 30
    im = Image.new("RGBA", (tw + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    for layer, col in ((sh, (0, 0, 0, 150)), (im, color + (255,))):
        d = ImageDraw.Draw(layer); x = pad
        for c, cw in zip(txt, widths):
            d.text((x, pad), c, font=f, fill=col); x += cw + tr
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.alpha_composite(sh, (0, 4)); out.alpha_composite(im)
    return {"im": out, "pad": pad, "w": tw, "blur": {}}

def blurred(item, r):
    r = int(round(r))
    if r <= 0: return item["im"]
    if r not in item["blur"]: item["blur"][r] = item["im"].filter(ImageFilter.GaussianBlur(r))
    return item["blur"][r]

def with_alpha(im, a):
    if a >= 0.999: return im
    arr = np.array(im); arr[..., 3] = (arr[..., 3] * a).astype(np.uint8); return Image.fromarray(arr)

def title(cv, item, cy, t, t_in, t_out, dur_in=0.9, dur_out=0.6, drift=18, x=None):
    """cinematic title: fade + de-blur + slow drift; fades out with slight blur."""
    if t < t_in or t > t_out + dur_out: return
    pin = ease((t - t_in) / dur_in); pout = ease((t - t_out) / dur_out) if t > t_out else 0
    a = pin * (1 - pout)
    if a <= 0.01: return
    r = 10 * (1 - pin) + 6 * pout
    im = with_alpha(blurred(item, r), a)
    xx = (W - item["w"]) / 2 if x is None else x
    yy = cy - im.size[1] / 2 + drift * (1 - e_out((t - t_in) / 2.5))
    cv.alpha_composite(im, (int(xx - item["pad"]), int(yy)))

def hline(cv, cy, half, t, t_in, t_out, col=COPPER, th=3):
    p = e_out((t - t_in) / 1.1) * (1 - ease((t - t_out) / 0.6) if t > t_out else 1)
    if p <= 0: return
    w = int(half * e_out((t - t_in) / 1.1))
    ImageDraw.Draw(cv).rectangle((W // 2 - w, cy, W // 2 + w, cy + th - 1), fill=col + (int(255 * p),))

def vgrad(y0, h, a0, a1):
    g = np.zeros((H, W, 4), np.uint8)
    g[y0:y0 + h, :, 3] = np.linspace(a0, a1, h)[:, None].astype(np.uint8)
    return Image.fromarray(g)
SHADE_MID = vgrad(560, 1000, 0, 0); SHADE_MID = Image.fromarray(
    np.dstack([np.zeros((H, W, 3), np.uint8),
               (np.clip(1 - np.abs(np.arange(H) - 960) / 520, 0, 1) ** 1.5 * 150).astype(np.uint8)[:, None].repeat(W, 1)]))
SHADE_LOW = Image.fromarray(
    np.dstack([np.zeros((H, W, 3), np.uint8),
               (np.clip((np.arange(H) - 1050) / 450, 0, 1) ** 1.1 * 235).astype(np.uint8)[:, None].repeat(W, 1)]))

def flare(length, color, amax):
    yy, xx = np.mgrid[0:120, 0:length]
    ax = np.exp(-((xx - length / 2) / (length / 4.2)) ** 2)
    ay = np.exp(-((yy - 60) / 7.0) ** 2) + 0.35 * np.exp(-((yy - 60) / 30.0) ** 2)
    a = np.clip(ax * ay * amax, 0, 255).astype(np.uint8)
    g = np.zeros((120, length, 4), np.uint8); g[..., :3] = color; g[..., 3] = a
    return Image.fromarray(g)
FLARE = flare(2200, (255, 190, 130), 170)
def radial(size, color, amax):
    yy, xx = np.mgrid[0:size, 0:size]
    r = np.sqrt((xx - size / 2) ** 2 + (yy - size / 2) ** 2) / (size / 2)
    g = np.zeros((size, size, 4), np.uint8); g[..., :3] = color
    g[..., 3] = (np.clip(1 - r, 0, 1) ** 2.4 * amax).astype(np.uint8); return Image.fromarray(g)
HALO = radial(900, (205, 120, 70), 70)

logo = Image.open(f"{REPO}/logo.png").convert("RGBA").resize((260, 260), Image.LANCZOS)
m = Image.new("L", logo.size, 0); ImageDraw.Draw(m).ellipse((0, 0, 259, 259), fill=255)
logo.putalpha(Image.fromarray(np.minimum(np.array(logo.split()[3]), np.array(m))))

T = dict(
    presents=text_img("BADO METAL SUNAR", "Medium", 40, CREAM, 0.42),
    t1=text_img("KİREMİT ÇATI", "SemiBold", 150, CREAM, 0.10),
    t2=text_img("PROJEMİZ", "SemiBold", 150, COPPER, 0.22),
    loc=text_img("ESENYURT  ·  İSTANBUL", "Medium", 38, CREAM, 0.38),
    done1=text_img("PROJE", "Medium", 64, CREAM, 0.55),
    done2=text_img("TESLİM EDİLDİ", "SemiBold", 150, CREAM, 0.10),
    done3=text_img("Çelik iskeletten kiremide, kendi ekibimizle.", "Medium", 46, CREAM, 0.04),
    brand=text_img("BADO METAL", "SemiBold", 120, CREAM, 0.28),
    slogan=text_img("ÇELİK ÇATI  ·  DEMİR KAPI  ·  KONSTRÜKSİYON", "Medium", 34, CREAM, 0.20),
    cta=text_img("Ücretsiz keşif için", "Medium", 46, CREAM, 0.04),
    phone=text_img("0538 274 93 91", "SemiBold", 118, COPPER, 0.06),
    foot=text_img("WhatsApp  ·  @badometal", "Medium", 40, CREAM, 0.20),
)
STEPS = ["ÇELİK İSKELET", "OSB KAPLAMA", "SU YALITIMI", "MEMBRAN VE ÇITA", "KİREMİT DÖŞEME"]
step_num = [text_img(f"0{i+1}", "SemiBold", 64, COPPER, 0.2) for i in range(5)]
step_txt = [text_img(s, "SemiBold", 80, CREAM, 0.22) for s in STEPS]

A0, C0 = S["A"], S["C"]; B0 = [S[f"B{i}"] for i in range(1, 6)]
A_END = B0[0] + 0.2
DONE_T = C0 + 1.6
D_END = TOTAL

def frame(t):
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # --- A: title sequence
    if t < A_END + 0.8:
        k = 1 - ease((t - (A_END - 0.5)) / 0.8)
        if k > 0: cv.alpha_composite(with_alpha(SHADE_MID, k))
        title(cv, T["presents"], 760, t, 0.5, A_END - 0.9, 1.0)
        title(cv, T["t1"], 880, t, 1.3, A_END - 0.7, 1.1)
        title(cv, T["t2"], 1030, t, 1.7, A_END - 0.6, 1.1)
        hline(cv, 1135, 150, t, 2.3, A_END - 0.6)
        title(cv, T["loc"], 1190, t, 2.6, A_END - 0.6, 0.9, drift=10)
        fx = -1600 + 2400 * ease(t / 4.4)
        cv.alpha_composite(with_alpha(FLARE, 0.55 * (1 - ease((t - 3.4) / 0.8))), (int(fx), 940))
    # --- B: process captions (lower third)
    if B0[0] - 0.3 <= t < C0 + 0.3:
        k = ease((t - B0[0] + 0.3) / 0.5) * (1 - ease((t - C0 + 0.2) / 0.5))
        cv.alpha_composite(with_alpha(SHADE_LOW, k))
        for i in range(5):
            ti = B0[i] - 0.05; to = (B0[i + 1] if i < 4 else C0) + 0.05
            title(cv, step_num[i], 1380, t, ti, to, 0.45, 0.3, drift=10)
            title(cv, step_txt[i], 1460, t, ti + 0.08, to, 0.45, 0.3, drift=10)
        # thin progress line inside lower bar area
        p = clamp((t - B0[0]) / (C0 - B0[0]))
        ImageDraw.Draw(cv).rectangle((140, 1545, 140 + int(800 * p), 1547), fill=COPPER + (int(220 * k),))
    # --- C: "PROJE TESLİM EDİLDİ"
    if C0 + 0.5 <= t < D0 + 0.3:
        tout = D0 - 0.7
        k = ease((t - DONE_T + 0.6) / 0.8) * (1 - ease((t - tout) / 0.6))
        if k > 0: cv.alpha_composite(with_alpha(SHADE_MID, k))
        title(cv, T["done1"], 845, t, DONE_T, tout, 1.0)
        hline(cv, 905, 230, t, DONE_T + 0.2, tout)
        title(cv, T["done2"], 1000, t, DONE_T + 0.45, tout, 1.2)
        title(cv, T["done3"], 1135, t, DONE_T + 1.1, tout, 1.0, drift=10)
        fx = 1100 - 2600 * ease((t - C0) / 5.5)
        cv.alpha_composite(with_alpha(FLARE, 0.45), (int(fx), 990))
    # --- D: end card on black
    if t >= D0:
        h = ease((t - D0 - 0.2) / 1.6)
        cv.alpha_composite(with_alpha(HALO, h), (W // 2 - 450, 640 - 450))
        a = ease((t - D0 - 0.2) / 1.2)
        if a > 0:
            sc = 0.92 + 0.08 * e_out((t - D0 - 0.2) / 3.0)
            lg = logo.resize((int(260 * sc), int(260 * sc)), Image.LANCZOS)
            cv.alpha_composite(with_alpha(lg, a), (int(W / 2 - lg.size[0] / 2), int(640 - lg.size[1] / 2)))
        title(cv, T["brand"], 880, t, D0 + 0.6, 99, 1.0)
        title(cv, T["slogan"], 975, t, D0 + 0.9, 99, 1.0, drift=8)
        hline(cv, 1035, 200, t, D0 + 1.1, 99)
        title(cv, T["cta"], 1110, t, D0 + 1.3, 99, 0.9, drift=10)
        title(cv, T["phone"], 1205, t, D0 + 1.45, 99, 1.0)
        title(cv, T["foot"], 1310, t, D0 + 1.7, 99, 0.9, drift=8)
    # --- cinema bars (slide in at start) + final fade
    b = int(BAR * e_out((t - 0.1) / 1.4))
    if b > 0:
        d = ImageDraw.Draw(cv)
        d.rectangle((0, 0, W, b), fill=(0, 0, 0, 255)); d.rectangle((0, H - b, W, H), fill=(0, 0, 0, 255))
    fade_in = 1 - ease(t / 0.9)
    fade_out = ease((t - (TOTAL - 0.6)) / 0.6)
    k = max(fade_in, fade_out)
    if k > 0: cv.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * k))))
    return cv

# ------------------------------------------------------------ 3) audio
MOFF = float(os.environ.get("MOFF", "0"))
AUD = f"{WORK}/audio.wav"
a_in, a_fc, labels = [], [], []
n = 0
if MUSIC != "-":
    a_in += ["-i", MUSIC]
    a_fc.append(f"[0:a]atrim={MOFF:.3f}:{MOFF+TOTAL:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.8,"
                f"afade=t=out:st={TOTAL-1.8:.3f}:d=1.8,volume=0.9[m]")
    labels.append("[m]"); n = 1
EVENTS = [("long_whoosh.wav", 1.0, 0.35), ("cine_boom.wav", DONE_T + 0.35, 0.55),
          ("long_whoosh.wav", D0 - 0.4, 0.3)]
for j, (f, at, vol) in enumerate(EVENTS):
    a_in += ["-i", f"{SFX}/{f}"]; ms = max(0, int(at * 1000))
    a_fc.append(f"[{n+j}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={vol},adelay={ms}|{ms}[e{j}]")
    labels.append(f"[e{j}]")
a_fc.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,atrim=0:{TOTAL:.3f},"
            f"alimiter=limit=0.92,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
subprocess.run(["ffmpeg", "-v", "error", "-y", *a_in, "-filter_complex", ";".join(a_fc), "-map", "[a]",
                "-ar", "44100", "-ac", "2", AUD], check=True)
print("audio ok")

# ------------------------------------------------------------ 4) composite
nfr = int(round(TOTAL * FPS))
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", BASE,
                      "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", AUD,
                      "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]",
                      "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-profile:v", "high", "-crf", "19",
                      "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                      "-t", f"{TOTAL:.3f}", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for fi in range(nfr):
    p.stdin.write(frame(fi / FPS).tobytes())
p.stdin.close(); p.wait()
if p.returncode: sys.exit("composite failed")
json.dump({"S": S, "D0": D0, "DONE_T": DONE_T, "TOTAL": TOTAL}, open(f"{WORK}/times.json", "w"))
print(f"OK {OUT} {TOTAL:.2f}s")
