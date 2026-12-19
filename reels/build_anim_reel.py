#!/usr/bin/env python3
"""Bado Metal - animasyon Reels: çelik iskelet + kiremit kaplama + kapanış kartı.
usage: build_anim_reel.py CLIP_A CLIP_B MUSIC OUT  [env MOFF]"""
import os, sys, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

A, B, MUSIC, OUT = sys.argv[1:5]
MOFF = float(os.environ.get("MOFF", "2.42"))
REPO = "/home/user/badometal"
FD = "/tmp/claude-0/s/185262514618/scratchpad/fonts"
W, H, FPS = 1080, 1920, 30
CLIPS = 10.083
OUTRO = 3.6
TOTAL = CLIPS + OUTRO
N = int(round(TOTAL * FPS))
COPPER = (214, 128, 72); CREAM = (244, 236, 224); WHITE = (255, 255, 255)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def font(w, s): return ImageFont.truetype(f"{FD}/BarlowCondensed-{w}.ttf", s)

def text_img(txt, w, size, color, track=0.0, shadow=True):
    f = font(w, size); sp = int(size * track)
    widths = [f.getbbox(ch)[2] - f.getbbox(ch)[0] if ch != " " else int(size * 0.28) for ch in txt]
    tw = sum(widths) + sp * (len(txt) - 1); asc, desc = f.getmetrics()
    pad = 30
    im = Image.new("RGBA", (tw + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); x = pad
    for ch, cw in zip(txt, widths):
        if ch != " ": d.text((x - f.getbbox(ch)[0], pad), ch, font=f, fill=color + (255,))
        x += cw + sp
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); a = im.split()[3].filter(ImageFilter.GaussianBlur(10))
        sh.putalpha(a.point(lambda v: int(v * 0.75)))
        out = Image.new("RGBA", im.size, (0, 0, 0, 0)); out.alpha_composite(sh); out.alpha_composite(im); im = out
    return im

def put(cv, item, cy, t, t_in, t_out, dur=0.6, drift=24, blur=True):
    if t < t_in or t > t_out + dur: return
    a = ease((t - t_in) / dur) * (1 - ease((t - t_out) / dur))
    if a <= 0.01: return
    im = item
    if blur and t < t_in + dur:
        r = (1 - ease((t - t_in) / dur)) * 8
        if r > 0.5: im = im.filter(ImageFilter.GaussianBlur(r))
    im = im.copy(); im.putalpha(im.split()[3].point(lambda v: int(v * a)))
    y = int(cy - im.height / 2 + (1 - ease((t - t_in) / dur)) * drift)
    cv.alpha_composite(im, (int(W / 2 - im.width / 2), y))

def hline(cv, cy, half, t, t_in, t_out, th=4):
    p = ease((t - t_in) / 0.7) * (1 - ease((t - t_out) / 0.5))
    if p <= 0: return
    hw = int(half * p); d = ImageDraw.Draw(cv)
    d.rectangle((W // 2 - hw, cy, W // 2 + hw, cy + th), fill=COPPER + (int(255 * p),))

def vgrad(h, a0, a1, top=True):
    g = np.linspace(a0, a1, h).astype(np.uint8)[:, None].repeat(W, 1)
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0)); im.putalpha(Image.fromarray(g)); return im

TOPSHADE = vgrad(620, 150, 0); BOTSHADE = vgrad(700, 0, 175)

T = dict(
    sub=text_img("BADO METAL", "SemiBold", 54, COPPER, 0.45),
    h1=text_img("KİREMİT ÇATI", "Bold", 150, WHITE, 0.03),
    h2=text_img("PROJEMİZ", "Bold", 150, COPPER, 0.08),
    s1=text_img("01   ÇELİK İSKELET", "SemiBold", 70, CREAM, 0.14),
    s2=text_img("02   KİREMİT KAPLAMA", "SemiBold", 70, CREAM, 0.14),
    end1=text_img("PROJE", "Bold", 132, WHITE, 0.12),
    end2=text_img("TESLİM EDİLDİ", "Bold", 132, COPPER, 0.06),
    o_name=text_img("BADO METAL", "Bold", 128, CREAM, 0.12),
    o_srv=text_img("Çelik çatı  ·  Demir kapı  ·  Konstrüksiyon", "Medium", 44, CREAM, 0.04),
    o_p1=text_img("0538 274 93 91", "SemiBold", 104, COPPER, 0.05),
    o_p2=text_img("0532 377 36 03", "SemiBold", 104, COPPER, 0.05),
    o_ft=text_img("WhatsApp  ·  @badometal", "Medium", 44, CREAM, 0.18),
)
logo = Image.open(f"{REPO}/logo.png").convert("RGBA").resize((300, 300), Image.LANCZOS)
m = Image.new("L", logo.size, 0); ImageDraw.Draw(m).ellipse((0, 0, 299, 299), fill=255)
logo.putalpha(Image.fromarray(np.minimum(np.array(logo.split()[3]), np.array(m))))

def overlay(t):
    cv = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if t < CLIPS:
        # top shade while titles are up
        sa = clamp(min(t / 0.4, 1)) * (1 - ease((t - 3.2) / 0.6)) + ease((t - 7.2) / 0.6) * (1 - ease((t - CLIPS + 0.2) / 0.3))
        if sa > 0.01:
            s = TOPSHADE.copy(); s.putalpha(s.split()[3].point(lambda v: int(v * clamp(sa)))); cv.alpha_composite(s, (0, 0))
        b = BOTSHADE.copy(); cv.alpha_composite(b, (0, H - 700))
        put(cv, T["sub"], 190, t, 0.15, 3.0)
        put(cv, T["h1"], 300, t, 0.35, 3.0)
        put(cv, T["h2"], 440, t, 0.6, 3.0)
        # step captions, bottom
        hline(cv, 1655, 170, t, 0.9, 4.6)
        put(cv, T["s1"], 1730, t, 1.0, 4.5, drift=14)
        hline(cv, 1655, 200, t, 5.4, 9.5)
        put(cv, T["s2"], 1730, t, 5.5, 9.4, drift=14)
        # closing line on finished roof
        put(cv, T["end1"], 300, t, 7.6, 9.6)
        put(cv, T["end2"], 430, t, 7.9, 9.6)
    else:
        u = t - CLIPS
        bg = Image.new("RGBA", (W, H), (14, 12, 11, int(255 * ease(u / 0.35)))); cv.alpha_composite(bg)
        if u > 0.15:
            a = ease((u - 0.15) / 0.6); sc = 0.9 + 0.1 * a
            lg = logo.resize((int(300 * sc), int(300 * sc)), Image.LANCZOS)
            lg.putalpha(lg.split()[3].point(lambda v: int(v * a)))
            cv.alpha_composite(lg, (W // 2 - lg.width // 2, 470 - lg.height // 2))
        put(cv, T["o_name"], 740, u, 0.35, 99)
        put(cv, T["o_srv"], 850, u, 0.55, 99, drift=12)
        hline(cv, 935, 150, u, 0.7, 99)
        put(cv, T["o_p1"], 1040, u, 0.8, 99, drift=14)
        put(cv, T["o_p2"], 1160, u, 0.95, 99, drift=14)
        put(cv, T["o_ft"], 1290, u, 1.15, 99, drift=12)
        fo = ease((u - (OUTRO - 0.35)) / 0.35)
        if fo > 0: cv.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * fo))))
    return cv

# 1) base video: joined + upscaled + graded, then freeze-extended under outro
base = "/tmp/claude-0/s/185262514618/scratchpad/yeni4/base.mp4"
grade = ("scale=1080:1920:flags=lanczos,unsharp=5:5:0.6,eq=contrast=1.06:saturation=1.08,"
         "colorbalance=rs=0.02:bs=-0.02:rh=0.03:bh=-0.02,vignette=PI/5,"
         f"tpad=stop_mode=clone:stop_duration={OUTRO + 0.5}")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", A, "-i", B, "-filter_complex",
                f"[0:v][1:v]concat=n=2:v=1:a=0,fps={FPS},{grade}[v]", "-map", "[v]",
                "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", base], check=True)

# 2) composite overlays frame by frame
dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", base, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
af = (f"[1:a]atrim={MOFF:.3f}:{MOFF + TOTAL:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.6,"
      f"afade=t=out:st={TOTAL - 1.2:.3f}:d=1.2,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                        "-r", str(FPS), "-i", "-", "-i", MUSIC, "-filter_complex", af, "-map", "0:v", "-map", "[a]",
                        "-c:v", "libx264", "-crf", "19", "-preset", "slow", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
                        "-t", f"{TOTAL:.3f}", OUT], stdin=subprocess.PIPE)
fsz = W * H * 3
for i in range(N):
    raw = dec.stdout.read(fsz)
    if len(raw) < fsz: break
    fr = Image.frombuffer("RGB", (W, H), raw).convert("RGBA")
    fr.alpha_composite(overlay(i / FPS))
    enc.stdin.write(fr.convert("RGB").tobytes())
enc.stdin.close(); enc.wait(); dec.kill()
print("done", OUT)
