#!/usr/bin/env python3
"""BADO METAL Reel v2 — project ad (proof + numbers + team).
usage: build_v2.py SOURCE.mp4 OUT.mp4
SOURCE = raw_all.mp4 (720x1280) or its AI-upscaled copy; same timeline:
  A 0.0-3.2 finished roof | B1..B5 3.2-9.7 process (1.3s each) | C 9.7-13.7 finished pan | D 13.7-17.2 end bg
"""
import os, subprocess, sys, json

SRC, OUT = sys.argv[1], sys.argv[2]
REPO = "/home/user/badometal"
FD = "/tmp/claude-0/s/185262514618/scratchpad/fonts"
BOLD, SEMI, MED = (f"{FD}/BarlowCondensed-{w}.ttf" for w in ("Bold", "SemiBold", "Medium"))
W, H, FPS = 1080, 1920, 30
COPPER, CREAM = "0xD0693A", "0xEBE7E1"
WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work")
os.makedirs(WORK, exist_ok=True)

sw = int(json.loads(subprocess.check_output(
    ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width", "-of", "json", SRC]))["streams"][0]["width"])
k = sw / 720
# burned-in "KİREMİT ÇATI PROJEMİZ" title in the user's clip (sky area) -> remove
DELOGO = f"delogo=x={int(125*k)}:y={int(190*k)}:w={int(470*k)}:h={int(50*k)}"
FIT = f"scale={W}:{H}:flags=lanczos,setsar=1,fps={FPS}"
SHARP = "unsharp=5:5:0.6:5:5:0.0" if sw < 1000 else "unsharp=3:3:0.3:3:3:0.0"

_n = [0]
def tf(t):
    _n[0] += 1; p = f"{WORK}/t{_n[0]}.txt"; open(p, "w", encoding="utf-8").write(t); return p

def dt(text, font, size, color, x, y, t0=0.0, fade=0.25, slide=0):
    a = f"if(lt(t,{t0}),0,min(1,(t-{t0})/{fade}))"
    yy = f"{y}+{slide}*(1-min(1,max(0,(t-{t0})/{fade})))" if slide else y
    return (f"drawtext=fontfile={font}:textfile={tf(text)}:fontsize={size}:fontcolor={color}"
            f":x={x}:y='{yy}':alpha='{a}':shadowcolor=black@0.6:shadowx=0:shadowy=3")

def band(y, h, a): return f"drawbox=x=0:y={y}:w=iw:h={h}:color=0x181A20@{a}:t=fill"
def top_shade(): return ",".join(band(*s) for s in [(0,320,.7),(320,200,.58),(520,140,.4),(660,120,.22),(780,100,.08)])
def zoom(d, z1=1.06):
    return (f"scale=w='{W}*(1+({z1}-1)*t/{d})':h='{H}*(1+({z1}-1)*t/{d})':eval=frame,crop={W}:{H}")

segs = []
def seg(name, ss, d, overlays, pre=""):
    vf = ",".join(x for x in [pre, FIT, SHARP, zoom(d), *overlays, "format=yuv420p"] if x)
    out = f"{WORK}/{name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", str(d), "-i", SRC, "-vf", vf,
                    "-an", "-r", str(FPS), "-c:v", "libx264", "-crf", "15", "-preset", "medium", out], check=True)
    segs.append((out, d))

# A — hook: finished roof first (proof)
seg("A", 0.1, 3.0, [top_shade(),
    dt("BU ÇATIYI", BOLD, 140, CREAM, "(w-text_w)/2", 270, 0.05, slide=40),
    dt("BİZ YAPTIK", BOLD, 176, COPPER, "(w-text_w)/2", 400, 0.35, slide=40),
    dt("Esenyurt · Kiremit çatı projesi", MED, 58, CREAM, "(w-text_w)/2", 600, 0.8)], pre=DELOGO)

# B — fast process cuts with the team
STEPS = ["ÇELİK İSKELET", "OSB KAPLAMA", "SU YALITIMI", "MEMBRAN + ÇITA", "KİREMİT"]
for i, t in enumerate(STEPS):
    bar = [f"drawbox=x={90+j*184}:y=250:w=172:h=10:color={COPPER if j <= i else 'white@0.35'}:t=fill" for j in range(5)]
    seg(f"B{i+1}", 3.2 + i*1.3 + 0.05, 1.15, [top_shade(), *bar,
        dt("KENDİ EKİBİMİZLE", SEMI, 50, COPPER, 90, 290),
        dt(f"{i+1}/5", BOLD, 90, CREAM, 90, 350),
        dt(t, BOLD, 120, CREAM, 90, 445, 0.0, fade=0.12)])

# C — finished pan with numbers
seg("C", 9.75, 3.9, [top_shade(),
    dt("5 AŞAMA", BOLD, 150, CREAM, 90, 270, 0.1, slide=30),
    dt("TEK EKİP", BOLD, 150, CREAM, 90, 420, 0.6, slide=30),
    dt("ANAHTAR TESLİM", BOLD, 150, COPPER, 90, 570, 1.1, slide=30)], pre=DELOGO)

# D — end card
d = 3.6
fc = (f"[0:v]{DELOGO},{FIT},boxblur=16:2,eq=brightness=-0.24:saturation=0.75[bg];"
      f"[1:v]scale=280:280,format=rgba,fade=t=in:st=0:d=0.3:alpha=1[lg];"
      f"[bg][lg]overlay=x=(W-w)/2:y=340:shortest=1,"
      + ",".join([
          dt("Sıradaki çatı sizinki olsun", SEMI, 68, CREAM, "(w-text_w)/2", 680, 0.15),
          dt("BADO METAL", BOLD, 150, CREAM, "(w-text_w)/2", 770, 0.3),
          f"drawbox=x=(iw-520)/2:y=960:w=520:h=6:color={COPPER}:t=fill",
          dt("Ücretsiz keşif · WhatsApp", SEMI, 64, COPPER, "(w-text_w)/2", 1000, 0.5),
          dt("0538 274 93 91", BOLD, 140, CREAM, "(w-text_w)/2", 1085, 0.6),
          dt("Esenyurt · İstanbul  |  @badometal", MED, 54, CREAM, "(w-text_w)/2", 1270, 0.8)])
      + ",format=yuv420p[v]")
out = f"{WORK}/D.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "13.75", "-t", str(d), "-i", SRC, "-loop", "1", "-i", f"{REPO}/logo.png",
                "-filter_complex", fc, "-map", "[v]", "-t", str(d), "-r", str(FPS), "-c:v", "libx264", "-crf", "15", out], check=True)
segs.append((out, d))

# join: hard cuts inside B (punchy), short fades A->B, B->C, C->D
lst = f"{WORK}/list.txt"
open(lst, "w").write("".join(f"file '{p}'\n" for p, _ in segs[1:6]))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", f"{WORK}/B.mp4"], check=True)
parts = [(segs[0][0], segs[0][1]), (f"{WORK}/B.mp4", sum(x for _, x in segs[1:6])), segs[6], segs[7]]
X = 0.2; ins = []; fl = []; prev = "[0:v]"; off = 0
for p, _ in parts: ins += ["-i", p]
for j in range(1, len(parts)):
    off += parts[j-1][1] - X
    fl.append(f"{prev}[{j}:v]xfade=transition=fade:duration={X}:offset={off:.3f}[x{j}]"); prev = f"[x{j}]"
total = sum(x for _, x in parts) - X*(len(parts)-1)
fl.append(f"{prev}fade=t=out:st={total-0.35:.3f}:d=0.35,format=yuv420p[v]")
subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
                "-filter_complex", ";".join(fl), "-map", "[v]", "-map", f"{len(parts)}:a",
                "-c:v", "libx264", "-profile:v", "high", "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", OUT], check=True)
print(f"OK {OUT} {total:.1f}s (source width {sw})")
