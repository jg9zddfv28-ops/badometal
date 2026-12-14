#!/usr/bin/env python3
"""BADO METAL Instagram Reel builder (1080x1920, 30fps) from the site's own footage."""
import os, subprocess, sys

REPO = "/home/user/badometal"
S = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(S, "bado-metal-reel.mp4")
W, H, FPS = 1080, 1920, 30
BOLD = f"{S}/fonts/BarlowCondensed-Bold.ttf"
SEMI = f"{S}/fonts/BarlowCondensed-SemiBold.ttf"
MED = f"{S}/fonts/BarlowCondensed-Medium.ttf"
COPPER = "0xD0693A"
CREAM = "0xEBE7E1"
TXT = f"{S}/txt"; SEG = f"{S}/seg"
os.makedirs(TXT, exist_ok=True); os.makedirs(SEG, exist_ok=True)

_n = [0]
def tf(text):
    _n[0] += 1
    p = f"{TXT}/t{_n[0]}.txt"
    open(p, "w", encoding="utf-8").write(text)
    return p

def dt(text, font, size, color, x, y, t0=0.0, t1=None, fade=0.35, border=0, shadow=True):
    a = f"if(lt(t,{t0}),0,min(1,(t-{t0})/{fade}))"
    if t1 is not None:
        a = f"if(lt(t,{t0}),0,if(gt(t,{t1}),max(0,1-(t-{t1})/{fade}),min(1,(t-{t0})/{fade})))"
    s = (f"drawtext=fontfile={font}:textfile={tf(text)}:fontsize={size}:fontcolor={color}"
         f":x={x}:y={y}:alpha='{a}'")
    if shadow:
        s += ":shadowcolor=black@0.55:shadowx=0:shadowy=3"
    if border:
        s += f":borderw={border}:bordercolor=black@0.35"
    return s

COVER = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}"

def zoom(dur, z0=1.0, z1=1.08):
    # gentle push-in for motion
    return (f"scale=w='{W}*({z0}+({z1}-{z0})*t/{dur})':h='{H}*({z0}+({z1}-{z0})*t/{dur})':eval=frame,"
            f"crop={W}:{H}")

def render(name, src, ss, dur, overlays, extra_pre="", src_pre="", loop=False):
    vf = (src_pre + "," if src_pre else "") + COVER
    vf = f"{vf},{extra_pre}" if extra_pre else vf
    vf += "," + ",".join(overlays) if overlays else ""
    vf += ",format=yuv420p"
    out = f"{SEG}/{name}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", str(dur), *(["-loop", "1", "-framerate", str(FPS)] if loop else []), "-i", src,
           "-vf", vf, "-an", "-r", str(FPS), "-c:v", "libx264", "-crf", "17", "-preset", "medium", out]
    subprocess.run(cmd, check=True)
    return out, dur

GRAD_TOP = "drawbox=x=0:y=0:w=iw:h=760:color=black@0.0:t=fill"  # placeholder (replaced below)

def shade(y, h, a):
    return f"drawbox=x=0:y={y}:w=iw:h={h}:color=0x181A20@{a}:t=fill"

def top_shade():
    # stepped dark band = cheap vertical gradient
    steps = [(0, 260, 0.62), (260, 160, 0.48), (420, 140, 0.32), (560, 120, 0.18), (680, 100, 0.08)]
    return ",".join(shade(y, h, a) for y, h, a in steps)

def bottom_shade():
    steps = [(1080, 120, 0.10), (1200, 140, 0.25), (1340, 160, 0.42), (1500, 420, 0.58)]
    return ",".join(shade(y, h, a) for y, h, a in steps)

segs = []

# 0) HOOK — welding
d = 4.2
segs.append(render("00-hook", f"{REPO}/img/hero-kaynak.mp4", 0.4, d, [
    top_shade(),
    dt("BİR ÇATI", BOLD, 132, CREAM, "(w-text_w)/2", 300, 0.15),
    dt("SIFIRDAN", BOLD, 168, COPPER, "(w-text_w)/2", 425, 0.45),
    dt("NASIL YAPILIR?", BOLD, 132, CREAM, "(w-text_w)/2", 590, 0.75),
    dt("6 adımda izleyin", MED, 54, CREAM, "(w-text_w)/2", 760, 1.4),
]))

# 1-6) process steps
STEPS = [
    ("1-iskelet", "ÇELİK İSKELET", "Taşıyıcı çelik iskelet kuruluyor"),
    ("2-osb", "OSB KAPLAMA", "İskeletin üstü OSB ile kapatılıyor"),
    ("3-yalitim", "SU YALITIMI", "Kenar ve parapetlere yalıtım"),
    ("4-membran", "MEMBRAN VE ÇITA", "Membran seriliyor, çıtalar çakılıyor"),
    ("5-kiremit", "KİREMİT DÖŞEME", "Kiremitler sıra sıra yerine"),
    ("6-bitmis", "TESLİM", "Bitmiş çatı, şehre karşı"),
]
d = 3.3
for i, (f, title, sub) in enumerate(STEPS, 1):
    # progress bar: 6 segments across the top (inside safe area)
    bar = []
    bx0, bw, gap, by = 90, 140, 12, 250
    for k in range(6):
        col = COPPER if k < i else "white@0.35"
        bar.append(f"drawbox=x={bx0 + k*(bw+gap)}:y={by}:w={bw}:h=10:color={col}:t=fill")
    segs.append(render(f"{i:02d}-{f}", f"{REPO}/img/surec/{f}.mp4", 0.3, d, [
        zoom(d, 1.0, 1.06),
        top_shade(),
        *bar,
        dt(f"{i:02d}", BOLD, 150, COPPER, 90, 300, 0.05),
        dt(title, BOLD, 112, CREAM, 90, 455, 0.2),
        dt(sub, MED, 54, CREAM, 90, 590, 0.45),
    ]))

# 7) services montage — real job photos
PH = [("celik-cati", "ÇELİK ÇATI", None),
      ("cift-kanat-kapi", "DEMİR KAPI", None),
      ("atolye-kapi", "KONSTRÜKSİYON", "ve kaynak işleri — anahtar teslim")]
for j, (f, label, sub) in enumerate(PH):
    d = 1.6 if sub is None else 2.4
    ov = [zoom(d, 1.0, 1.08), bottom_shade(),
          dt(label, BOLD, 128, CREAM, 90, 1250, 0.05, fade=0.2)]
    if sub:
        ov.append(dt(sub, MED, 56, COPPER, 90, 1395, 0.4))
    segs.append(render(f"07-{j}-{f}", f"{REPO}/img/{f}.jpg", 0, d, ov, loop=True))

# 8) end card — blurred finished roof + logo + contact
d = 4.6
logo = f"{REPO}/logo.png"
out = f"{SEG}/08-end.mp4"
fc = (
    f"[0:v]{COVER},trim=0:{d},setpts=PTS-STARTPTS,boxblur=18:2,eq=brightness=-0.22:saturation=0.7[bg];"
    f"[1:v]scale=300:300,format=rgba,fade=t=in:st=0:d=0.4:alpha=1[lg];"
    f"[bg][lg]overlay=x=(W-w)/2:y=330:shortest=1,"
    + ",".join([
        dt("BADO METAL", BOLD, 150, CREAM, "(w-text_w)/2", 680, 0.2),
        dt("Esenyurt · İstanbul", MED, 58, CREAM, "(w-text_w)/2", 850, 0.4),
        f"drawbox=x=(iw-560)/2:y=975:w=560:h=6:color={COPPER}:t=fill",
        dt("Ücretsiz keşif ve teklif için", SEMI, 64, CREAM, "(w-text_w)/2", 1030, 0.7),
        dt("WhatsApp", BOLD, 92, COPPER, "(w-text_w)/2", 1115, 0.9),
        dt("0538 274 93 91", BOLD, 132, CREAM, "(w-text_w)/2", 1225, 1.1),
        dt("@badometal", MED, 62, CREAM, "(w-text_w)/2", 1410, 1.4),
    ])
    + ",format=yuv420p[v]"
)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", f"{REPO}/img/surec/6-bitmis.mp4",
                "-loop", "1", "-i", logo, "-filter_complex", fc, "-map", "[v]", "-t", str(d),
                "-r", str(FPS), "-c:v", "libx264", "-crf", "17", out], check=True)
segs.append((out, d))

# join with short crossfades
X = 0.25
inputs, parts = [], []
for p, _ in segs:
    inputs += ["-i", p]
off = 0.0; prev = "[0:v]"
for k in range(1, len(segs)):
    off += segs[k-1][1] - X
    lab = f"[x{k}]"
    trans = "fade"
    parts.append(f"{prev}[{k}:v]xfade=transition={trans}:duration={X}:offset={off:.3f}{lab}")
    prev = lab
total = sum(dd for _, dd in segs) - X * (len(segs) - 1)
parts.append(f"{prev}fade=t=out:st={total-0.4:.3f}:d=0.4,format=yuv420p[v]")
cmd = ["ffmpeg", "-v", "error", "-y", *inputs,
       "-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
       "-filter_complex", ";".join(parts), "-map", "[v]", "-map", f"{len(segs)}:a",
       "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-crf", "19", "-preset", "slow",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", OUT]
subprocess.run(cmd, check=True)
print(f"OK {OUT} {total:.1f}s")
