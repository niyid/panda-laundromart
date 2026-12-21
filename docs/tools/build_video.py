#!/usr/bin/env python3
"""Build docs/media/panda-tour.mp4 (and a README preview GIF) from docs/screenshots/.

usage: build_video.py <docs_dir> [--budget SECONDS]
Resumable: finished clips are cached in <docs_dir>/../.video_cache; rerun until it prints DONE.
Needs: ffmpeg, Pillow, DejaVu fonts.
"""
import json, os, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFilter, ImageFont

docs = sys.argv[1]
budget = int(sys.argv[sys.argv.index('--budget') + 1]) if '--budget' in sys.argv else 10**9
shots, media = f'{docs}/screenshots', f'{docs}/media'
import tempfile
cache = os.environ.get('VIDEO_CACHE', os.path.join(tempfile.gettempdir(), 'panda_video_cache')); os.makedirs(cache, exist_ok=True)  # never inside the repo
W, H = 1920, 1080
NAVY, DARK, YELLOW, WHITE, SOFT = (11, 35, 86), (6, 18, 48), (255, 193, 7), (255, 255, 255), (203, 213, 235)
FD = '/usr/share/fonts/truetype/dejavu/'
font = lambda size, bold=False: ImageFont.truetype(FD + ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'), size)
logo = Image.open(f'{media}/panda-logo.png').convert('RGBA')
entries = json.load(open(f'{shots}/manifest.json'))

def background():
    bg = Image.new('RGB', (W, H), NAVY); px = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / H; px.line([(0, y), (W, y)], fill=tuple(int(NAVY[i] * (1 - t) + DARK[i] * t) for i in range(3)))
    return bg

def wrap(draw, text, f, width):
    lines, cur = [], ''
    for word in text.split():
        trial = (cur + ' ' + word).strip()
        if draw.textlength(trial, font=f) <= width: cur = trial
        else: lines.append(cur); cur = word
    return lines + [cur] if cur else lines

def slide(i, total, e):
    im = background(); shot = Image.open(f"{shots}/{e['file']}").convert('RGB').resize((1536, 864), Image.LANCZOS)
    sh = Image.new('RGBA', (1536 + 80, 864 + 80), (0, 0, 0, 0)); ImageDraw.Draw(sh).rectangle((40, 40, 1576, 904), fill=(0, 0, 0, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(18)); im.paste(sh, (192 - 40, 36 - 40 + 14), sh); im.paste(shot, (192, 36))
    d = ImageDraw.Draw(im); d.rectangle((190, 34, 192 + 1536, 36 + 864), outline=(255, 255, 255), width=2)
    lg = logo.resize((150, 150), Image.LANCZOS); im.paste(lg, (30, 915), lg)
    d.text((210, 918), e['title'], font=font(38, True), fill=WHITE)
    for k, line in enumerate(wrap(d, e['caption'], font(25), 1380)[:3]): d.text((210, 970 + k * 34), line, font=font(25), fill=SOFT)
    d.text((W - 60, 925), f'{i:02d} / {total:02d}', font=font(28, True), fill=YELLOW, anchor='ra')
    return im

def card(kind):
    im = background(); d = ImageDraw.Draw(im)
    if kind == 'intro':
        lg = logo.resize((560, 560), Image.LANCZOS); im.paste(lg, (170, 260), lg)
        d.text((800, 330), 'Panda', font=font(120, True), fill=WHITE); d.text((800, 460), 'Laundromart', font=font(120, True), fill=WHITE)
        d.text((804, 620), 'Laundry & cleaning management', font=font(42, True), fill=YELLOW)
        d.text((804, 685), 'Odoo 20 back office  ·  Android app for customers, riders and cleaners', font=font(28), fill=SOFT)
        d.text((804, 735), 'A guided tour of the back office', font=font(28), fill=SOFT)
    else:
        lg = logo.resize((380, 380), Image.LANCZOS); im.paste(lg, ((W - 380) // 2, 150), lg)
        d.text((W // 2, 590), 'Built on open-source Odoo 20', font=font(56, True), fill=WHITE, anchor='ma')
        d.text((W // 2, 680), 'Laundry  ·  Cleaning  ·  Riders  ·  Branches  ·  Paystack  ·  Push notifications', font=font(32), fill=SOFT, anchor='ma')
        d.text((W // 2, 790), 'github.com/niyid/panda-laundromart', font=font(46, True), fill=YELLOW, anchor='ma')
        d.text((W // 2, 870), 'LGPL-3 licensed', font=font(28), fill=SOFT, anchor='ma')
    return im

total = len(entries)
plan = [('00-intro', card('intro'), 4.0)] + [(f'{i:02d}-slide', slide(i, total, e), 4.5) for i, e in enumerate(entries, 1)] + [(f'{total + 1:02d}-outro', card('outro'), 5.0)]
os.makedirs(f'{cache}/frames', exist_ok=True)
t0 = time.time(); clips = []
for name, img, dur in plan:
    png, clip = f'{cache}/frames/{name}.png', f'{cache}/{name}.mp4'; clips.append(clip)
    if not os.path.exists(png): img.save(png)
    if os.path.exists(clip): continue
    if time.time() - t0 > budget: continue
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '30', '-loop', '1', '-i', png, '-t', str(dur),
                    '-vf', f'fade=t=in:st=0:d=0.4,fade=t=out:st={dur - 0.4}:d=0.4,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast',
                    '-crf', '24', '-r', '30', clip], check=True)
missing = [c for c in clips if not os.path.exists(c)]
if missing:
    print(f'PARTIAL: {len(clips) - len(missing)}/{len(clips)} clips; rerun to continue'); sys.exit(2)
open(f'{cache}/list.txt', 'w').write(''.join(f"file '{c}'\n" for c in clips))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'{cache}/list.txt', '-c', 'copy',
                '-movflags', '+faststart', f'{media}/panda-tour.mp4'], check=True)
# small looping GIF for the README (each slide shown for ~2.5 s)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '0.4', '-pattern_type', 'glob', '-i', f'{cache}/frames/*.png',
                '-vf', 'scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=none',
                '-loop', '0', f'{media}/panda-tour.gif'], check=True)
print('DONE', round(os.path.getsize(f'{media}/panda-tour.mp4') / 1e6, 1), 'MB mp4;', round(os.path.getsize(f'{media}/panda-tour.gif') / 1e6, 1), 'MB gif')
