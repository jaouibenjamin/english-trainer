#!/usr/bin/env python3
"""Builds the welcome film from its title-less master: renders the closing title, puts it on the frozen last shot, and
encodes the two files the game plays. Free to re-run (no generation), e.g. when the platform is renamed.

    python3 tools/intro_film.py MASTER OUTDIR [--l1 "ברוכים הבאים"] [--l2 "לניצני אופק!"] [--at 34.0]

MASTER is a local copy of the title-less master (540 x 982, the final sound mix, no title; not in the repo, its sha256
is in docs/ART_LEDGER.md). Writes OUTDIR/full.mp4 (540 x 982,
about 1.8 Mbit/s, the default) and OUTDIR/light.mp4 (390 x 710, about 3 MB, for phones on slow or saved-data
connections), and prints their sizes and sha256 for assets/al/sources.tsv.

A master at another width (the native 704 x 1280 one, kept outside the repo because of its size) gives OUTDIR/share.mp4
instead: the same film at that size, for sharing (the teacher, a presentation); the title scales with the width.

    python3 tools/intro_film.py MASTER720 OUTDIR --hd

    python3 tools/intro_film.py MASTER1080 OUTDIR --fhd

With --hd and a 720 x 1280 master it writes OUTDIR/hd.mp4 (2x screens, about 2.2 Mbit/s, about 10 MB); with --fhd and
a 1080 x 1920 master, OUTDIR/fhd.mp4 (3x screens, about 3 Mbit/s, about 12 MB). Every output plays on the device floor
(current Android, iPhone 14 and up) at the first attempt: H.264 High, yuv420p, level 3.1 (540, 720) or 4.0 (1080),
no B-frame pyramid, constant 30 fps, AAC-LC stereo 48 kHz, +faststart (docs/INTRO.md).

The title: "ברוכים הבאים" in Rubik Bubbles (aqua, glowing), "לניצני אופק!" in Rubik Moonrocks (gold with moon craters),
each letter popping in, then a glint passing over them. Fonts: Google Fonts, SIL Open Font License, loaded at render
time; only pictures of them end up in the film. Needs ffmpeg, Playwright and Chrome (/usr/bin/google-chrome).
"""
import argparse, asyncio, hashlib, os, subprocess, sys, tempfile

TPL = """<!doctype html><html dir="rtl"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Rubik+Bubbles&family=Rubik+Moonrocks&display=block" rel="stylesheet">
<style>
html,body{margin:0;background:transparent}
.box{width:540px;height:330px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;position:relative;overflow:hidden}
.r{white-space:nowrap;direction:rtl}
.a,.b{display:inline-block;opacity:0;animation:pop .55s cubic-bezier(.2,1.6,.4,1) both}
.r:first-child .sp{display:inline-block;width:16px}.r:nth-child(2) .sp{display:inline-block;width:26px}
.a{font:400 46px 'Rubik Bubbles';color:#9FFBEA;filter:drop-shadow(0 2px 0 #0b4f63) drop-shadow(0 0 10px rgba(46,230,197,.85))}
.b{font:400 74px 'Rubik Moonrocks';background:linear-gradient(#FFF6C8,#FFD23F 45%,#FF9A3C);-webkit-background-clip:text;background-clip:text;color:transparent;filter:drop-shadow(0 4px 0 #7a2e0b) drop-shadow(0 0 2px #2a1000) drop-shadow(0 0 16px rgba(255,170,60,.8))}
@keyframes pop{0%{opacity:0;transform:translateY(-60px) scale(.2) rotate(-25deg)}60%{opacity:1;transform:translateY(6px) scale(1.18) rotate(6deg)}100%{opacity:1;transform:none}}
.shine{position:absolute;inset:0;background:linear-gradient(105deg,transparent 40%,rgba(255,255,255,.75) 50%,transparent 60%);mix-blend-mode:overlay;transform:translateX(-120%);animation:sh .7s ease-in-out 1.75s both}
@keyframes sh{to{transform:translateX(120%)}}
</style></head><body><div class="box" id="box"><div class="r">L1</div><div class="r">L2</div><div class="shine"></div></div></body></html>"""


def spans(s, cls, d0, step):
    out, i = [], 0
    for ch in s:
        if ch == ' ':
            out.append('<span class="sp"> </span>'); continue
        out.append(f'<span class="{cls}" style="animation-delay:{d0 + i * step:.3f}s">{ch}</span>'); i += 1
    return ''.join(out)


async def frames(html, outdir, n=78, dsf=1):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'))
        pg = await b.new_page(viewport={'width': 540, 'height': 330}, device_scale_factor=dsf)
        await pg.set_content(html); await pg.wait_for_timeout(2500)
        await pg.evaluate("document.getAnimations().forEach(a=>a.pause())")
        for k in range(n):
            await pg.evaluate(f"document.getAnimations().forEach(a=>a.currentTime={k / 30 * 1000})")
            await pg.locator('#box').screenshot(path=os.path.join(outdir, f'{k:03d}.png'), omit_background=True)
        await b.close()


def run(*a):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', *a], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('master'); ap.add_argument('outdir')
    ap.add_argument('--l1', default='ברוכים הבאים'); ap.add_argument('--l2', default='לניצני אופק!')
    ap.add_argument('--at', type=float, default=34.0, help='second at which the title starts')
    ap.add_argument('--hd', action='store_true', help='a 720 x 1280 master: write hd.mp4, the tier for 2x screens')
    ap.add_argument('--fhd', action='store_true', help='a 1080 x 1920 master: write fhd.mp4, the tier for 3x screens')
    o = ap.parse_args()
    os.makedirs(o.outdir, exist_ok=True)
    html = TPL.replace('L1', spans(o.l1, 'a', 0, 0.05)).replace('L2', spans(o.l2, 'b', 0.55, 0.07))
    W, H = map(int, subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', o.master],
                                   capture_output=True, text=True, check=True).stdout.strip().split(','))
    with tempfile.TemporaryDirectory() as td:
        asyncio.run(frames(html, td, dsf=max(1, -(-W // 540))))  # render the title at the film's own scale, so 4K stays sharp
        k = W / 540; y = int(H * 0.2 - 165 * k)
        sc = '' if W == 540 else f',scale={round(540 * k / 2) * 2}:-2'
        ov = f"[1:v]format=rgba{sc},setpts=PTS-STARTPTS+{o.at}/TB[t];[0:v][t]overlay=0:{y}:eof_action=repeat:format=auto,format=yuv420p"
        SAFE = ['-pix_fmt', 'yuv420p', '-r', '30', '-x264-params', 'b-pyramid=none', '-movflags', '+faststart']
        if o.hd or o.fhd:
            out = os.path.join(o.outdir, 'fhd.mp4' if o.fhd else 'hd.mp4')
            rate = ['-b:v', '2900k', '-maxrate', '3300k', '-bufsize', '6600k', '-level', '4.0'] if o.fhd else ['-crf', '23', '-maxrate', '2300k', '-bufsize', '4600k', '-level', '3.1']
            run('-i', o.master, '-framerate', '30', '-i', os.path.join(td, '%03d.png'), '-filter_complex', ov + '[v]', '-map', '[v]', '-map', '0:a',
                '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'veryslow', '-tune', 'animation', *rate,
                '-c:a', 'aac', '-profile:a', 'aac_low', '-b:a', '112k', '-ar', '48000', '-ac', '2', *SAFE, out)
            print(out, os.path.getsize(out), hashlib.sha256(open(out, 'rb').read()).hexdigest())
            return
        if W != 540:
            big = W >= 1500  # 4K: a higher bit rate, else the upscale is wasted
            share = os.path.join(o.outdir, 'share4k.mp4' if big else 'share.mp4')
            run('-i', o.master, '-framerate', '30', '-i', os.path.join(td, '%03d.png'), '-filter_complex', ov + '[v]', '-map', '[v]', '-map', '0:a',
                '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '19', '-maxrate', '16000k' if big else '4500k', '-bufsize', '32000k' if big else '9000k',
                '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart', share)
            print(share, os.path.getsize(share), hashlib.sha256(open(share, 'rb').read()).hexdigest())
            return
        full = os.path.join(o.outdir, 'full.mp4'); light = os.path.join(o.outdir, 'light.mp4')
        run('-i', o.master, '-framerate', '30', '-i', os.path.join(td, '%03d.png'), '-filter_complex', ov + '[v]', '-map', '[v]', '-map', '0:a',
            '-c:v', 'libx264', '-profile:v', 'high', '-level', '3.1', '-preset', 'slow', '-crf', '21', '-maxrate', '1800k', '-bufsize', '3600k',
            '-c:a', 'aac', '-profile:a', 'aac_low', '-b:a', '128k', '-ar', '48000', '-ac', '2', *SAFE, full)
        run('-i', o.master, '-framerate', '30', '-i', os.path.join(td, '%03d.png'), '-filter_complex', ov + ',scale=390:710:flags=lanczos[v]', '-map', '[v]', '-map', '0:a',
            '-c:v', 'libx264', '-profile:v', 'main', '-level', '3.1', '-preset', 'slow', '-b:v', '520k', '-maxrate', '700k', '-bufsize', '1400k',
            '-c:a', 'aac', '-profile:a', 'aac_low', '-b:a', '96k', '-ar', '48000', '-ac', '2', *SAFE, light)
    for f in (full, light):
        print(f, os.path.getsize(f), hashlib.sha256(open(f, 'rb').read()).hexdigest())


if __name__ == '__main__':
    sys.exit(main())
