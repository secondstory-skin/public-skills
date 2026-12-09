#!/usr/bin/env python3
"""Build the recap page, the 9:16 story frames and the story video from a data.json.

Usage:
  python3 build.py data.json --out out/                 # page only: out/index.html
  python3 build.py data.json --out out/ --video         # + out/frames/*.png + out/story.mp4
  python3 build.py data.json --out out/ --video --hold 10 --first-hold 5

Needs: Google Chrome or Chromium (for rendering), and for --video: ffmpeg, Pillow, numpy
(pip install pillow numpy). Fonts load from Google Fonts, so render with a network connection.
"""
import argparse, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument('data')
ap.add_argument('--out', default='out')
ap.add_argument('--video', action='store_true')
ap.add_argument('--hold', type=float, default=10, help='seconds per story')
ap.add_argument('--first-hold', type=float, default=None, help='seconds for the first story (default: same as --hold)')
ap.add_argument('--fps', type=int, default=30)
ap.add_argument('--chrome', default=None, help='path to Chrome/Chromium if not auto-detected')
a = ap.parse_args()

data = json.load(open(a.data))
out = os.path.abspath(a.out)
os.makedirs(out, exist_ok=True)
tpl = open(os.path.join(HERE, '..', 'template.html')).read()
page = tpl.replace('/*__DATA__*/', 'window.DATA=' + json.dumps(data).replace('</', '<\\/') + ';')
open(os.path.join(out, 'index.html'), 'w').write(page)
print('page:', os.path.join(out, 'index.html'))
if not a.video:
    sys.exit(0)

def find_chrome():
    for c in [a.chrome, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
              '/Applications/Chromium.app/Contents/MacOS/Chromium',
              shutil.which('google-chrome'), shutil.which('chromium'), shutil.which('chromium-browser'), shutil.which('chrome')]:
        if c and os.path.exists(c):
            return c
    sys.exit('Chrome/Chromium not found: pass --chrome /path/to/chrome')

if not shutil.which('ffmpeg'):
    sys.exit('ffmpeg not found (macOS: brew install ffmpeg)')
import numpy as np
from PIL import Image

chrome = find_chrome()
n_cards = 5 + bool(data.get('tools')) + bool(data.get('calls')) + bool(data.get('words'))
frames = os.path.join(out, 'frames')
os.makedirs(frames, exist_ok=True)
for i in range(1, n_cards + 1):
    png = os.path.join(frames, f'card{i}.png')
    subprocess.run([chrome, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--window-size=432,768',
                    '--force-device-scale-factor=2.5', '--virtual-time-budget=6000', f'--screenshot={png}',
                    f'file://{out}/index.html?story={i}'], capture_output=True)
    print('frame:', png)

W, H, FPS, N = 1080, 1920, a.fps, n_cards
M, GAP, BY, BH = 40, 10, 44, 8
SEG = (W - 2 * M - GAP * (N - 1)) / N
holds = [a.first_hold if (i == 0 and a.first_hold) else a.hold for i in range(N)]

def seg(i):
    x0 = M + i * (SEG + GAP)
    return int(round(x0)), int(round(x0 + SEG))

bases = []
for k in range(N):
    img = np.asarray(Image.open(os.path.join(frames, f'card{k+1}.png')).convert('RGB').resize((W, H))).copy()
    top = img[:BY + BH + 30].astype(np.float32)
    img[:BY + BH + 30] = (top * (1 - np.linspace(.32, 0, top.shape[0])[:, None, None])).astype(np.uint8)
    for i in range(N):
        x0, x1 = seg(i)
        alpha = 1.0 if i < k else .38
        r = img[BY:BY + BH, x0:x1].astype(np.float32)
        img[BY:BY + BH, x0:x1] = (r * (1 - alpha) + 255 * alpha).astype(np.uint8)
    bases.append(img)

mp4 = os.path.join(out, 'story.mp4')
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                       '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19',
                       '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mp4], stdin=subprocess.PIPE)
for k in range(N):
    x0, x1 = seg(k)
    total = int(round(holds[k] * FPS))
    for f in range(total):
        fr = bases[k].copy()
        fill = x0 + int(round((x1 - x0) * (f + 1) / total))
        fr[BY:BY + BH, x0:fill] = 255
        ff.stdin.write(fr.tobytes())
ff.stdin.close()
ff.wait()
print('video:', mp4, f'({sum(holds):.0f}s, {N} stories)')
