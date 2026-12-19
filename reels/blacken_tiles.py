#!/usr/bin/env python3
"""Kiremit rengini antrasit/siyaha çevirir; kırmızı çelik iskeleti korur.
usage: blacken.py IN.mp4 OUT.mp4 [single_frame_time_for_test]"""
import sys, subprocess, numpy as np
from PIL import Image

IN, OUT = sys.argv[1], sys.argv[2]
W, H = 720, 1280
Y0, FEATHER = 560, 40          # only the roof area (below the horizon line)

def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

ys = np.arange(H, dtype=np.float32)[:, None]
ymask = smooth(ys, Y0 - FEATHER, Y0 + FEATHER)

T = 0.0
def process(rgb):
    f = rgb.astype(np.float32) / 255
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    mx = f.max(-1); mn = f.min(-1); d = mx - mn + 1e-6
    s = d / (mx + 1e-6)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    # tiles: warm brown-red, moderate saturation; steel: pure red, high saturation
    dim = 1 - smooth(mx, 0.26, 0.34)            # shadowed tiles: dark; steel stays brighter
    hue_w = np.maximum(smooth(h, 3, 8), dim * np.maximum(smooth(h, -1, 0.5), smooth(h, 330, 345))) * (1 - smooth(h, 32, 45))
    sat_w = smooth(s, 0.10, 0.2) * np.maximum(1 - smooth(s, 0.50, 0.60), dim)
    w = hue_w * sat_w
    # once the steel is covered, take every warm pixel (shadowed tiles are deeper red)
    hb = np.maximum(smooth(h, -1, 0.5) * (1 - smooth(h, 32, 45)), smooth(h, 330, 345))
    wb = hb * smooth(s, 0.08, 0.18)
    k = np.maximum(smooth(np.float32(T), 2.6, 3.0), smooth(np.float32(T), 1.9, 2.3) * smooth(ys, 760, 840))
    w = (w * (1 - k) + np.maximum(w, wb) * k) * ymask
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    # Kling-like anthracite: tile highlights kept, cool blue-grey sheen
    dark = np.clip((lum - 0.05) * 0.78, 0, 1) ** 1.1
    tgt = np.clip(np.stack([dark * 0.95 + 0.03, dark * 0.98 + 0.033, dark * 1.05 + 0.04], -1), 0, 1)
    out = f * (1 - w[..., None]) + tgt * w[..., None]
    return (np.clip(out, 0, 1) * 255).astype(np.uint8)

if len(sys.argv) > 3:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", sys.argv[3], "-i", IN, "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    T = float(sys.argv[3])
    Image.fromarray(process(np.frombuffer(raw, np.uint8).reshape(H, W, 3))).save(OUT); sys.exit()

dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", IN, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                        "-r", "24", "-i", "-", "-c:v", "libx264", "-crf", "12", "-preset", "fast",
                        "-pix_fmt", "yuv420p", OUT], stdin=subprocess.PIPE)
n = W * H * 3
i = 0
while True:
    T = i / 24; i += 1
    raw = dec.stdout.read(n)
    if len(raw) < n: break
    enc.stdin.write(process(np.frombuffer(raw, np.uint8).reshape(H, W, 3)).tobytes())
enc.stdin.close(); enc.wait()
