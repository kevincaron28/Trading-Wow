"""Assemble the face lab output (private R&D): pose sheet, close-up clips with voice, before/after.

  python studio3d/face_compose.py --ep EP_DIR --frames FRAMES_DIR --out OUT_DIR
Needs Pillow and ffmpeg. Frame k of a window shows timeline frame fr(start) + 2(k-1) at 15 fps.
"""
import argparse, json, math, pathlib, subprocess as sp, tempfile
from PIL import Image, ImageDraw, ImageFont

FPS, STEP = 30, 2


def font(size):
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/inter/Inter-Bold.ttf'):
        try: return ImageFont.truetype(f, size)
        except OSError: pass
    return ImageFont.load_default()


def label(im, text, size=22):
    im = im.convert('RGB'); d = ImageDraw.Draw(im); f = font(size)
    w = d.textlength(text, font=f)
    d.rectangle((0, 0, w + 20, size + 14), fill=(10, 14, 30)); d.text((10, 6), text, font=f, fill=(242, 196, 82))
    return im


def sheet(ep, out):
    meta = ep / 'sheet' / 'poses.json'
    if not meta.exists(): return None
    poses = json.loads(meta.read_text()); cols = 4
    ims = [label(Image.open(ep / 'sheet' / p['file']), p['label'], 18) for p in poses]
    w, h = ims[0].size; rows = math.ceil(len(ims) / cols)
    s = Image.new('RGB', (cols * w, rows * h), (10, 14, 30))
    for i, im in enumerate(ims): s.paste(im, ((i % cols) * w, (i // cols) * h))
    s.save(out / 'pose-sheet.png'); return s.size


def clip(frames, wav, start, dst, tag=None):
    files = sorted(frames.glob('frame-*.png'))
    if not files: return 0
    with tempfile.TemporaryDirectory() as td:
        for i, f in enumerate(files):
            im = Image.open(f)
            if tag: im = label(im, tag)
            im.convert('RGB').save(pathlib.Path(td) / f'f{i + 1:05d}.png')
        off = (round(start * FPS)) / FPS
        sp.run(['ffmpeg', '-y', '-v', 'error', '-framerate', str(FPS // STEP), '-i', f'{td}/f%05d.png', '-ss', f'{off:.3f}',
                '-t', f'{len(files) * STEP / FPS:.3f}', '-i', str(wav), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18',
                '-c:a', 'aac', '-b:a', '160k', '-shortest', str(dst)], check=True)
    return len(files)


def main():
    p = argparse.ArgumentParser(); p.add_argument('--ep', type=pathlib.Path, required=True)
    p.add_argument('--frames', type=pathlib.Path, required=True); p.add_argument('--out', type=pathlib.Path, required=True)
    a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    report = dict(sheet=sheet(a.ep, a.out), clips=[])
    wav = a.ep / 'voice.wav'
    for w in json.loads((a.ep / 'windows.json').read_text()):
        name, start = w['name'], w['start']
        b, f = a.frames / 'before' / name, a.frames / 'after' / name
        nb = clip(b, wav, start, a.out / f'{name}-before.mp4', 'Dec 17 driver') if b.exists() else 0
        na = clip(f, wav, start, a.out / f'{name}-after.mp4', 'New face driver') if f.exists() else 0
        row = dict(window=w, before_frames=nb, after_frames=na)
        if nb and na:
            sp.run(['ffmpeg', '-y', '-v', 'error', '-i', str(a.out / f'{name}-before.mp4'), '-i', str(a.out / f'{name}-after.mp4'),
                    '-filter_complex', '[0:v][1:v]hstack=inputs=2[v]', '-map', '[v]', '-map', '1:a?', '-c:v', 'libx264',
                    '-pix_fmt', 'yuv420p', '-crf', '18', '-c:a', 'copy', str(a.out / f'{name}-before-after.mp4')], check=True)
            fb, fa = sorted(b.glob('frame-*.png')), sorted(f.glob('frame-*.png'))
            n = min(len(fb), len(fa)); pick = [round(i * (n - 1) / 7) for i in range(8)] if n >= 8 else list(range(n))
            ims = [(label(Image.open(fb[i]), 'Dec 17', 16), label(Image.open(fa[i]), 'New', 16)) for i in pick]
            tw, th = ims[0][0].size; tw, th = tw // 2, th // 2
            g = Image.new('RGB', (len(ims) * tw, 2 * th), (10, 14, 30))
            for c, (x, y) in enumerate(ims):
                g.paste(x.resize((tw, th)), (c * tw, 0)); g.paste(y.resize((tw, th)), (c * tw, th))
            g.save(a.out / f'{name}-frames.png'); row['frames_png'] = f'{name}-frames.png'
        report['clips'].append(row)
    (a.out / 'face-lab.json').write_text(json.dumps(report, indent=2)); print('FACE LAB', json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
