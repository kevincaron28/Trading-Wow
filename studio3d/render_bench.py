"""Time the same frames at each render quality (final, preview, eevee) on one machine, for render_quality.py.
  blender -b performed.blend --python render_bench.py -- --out DIR [--frames 3]
Writes DIR/<quality>-frame-NNNNN.png and DIR/bench.json (seconds per frame), and prints BENCH lines.
"""
import bpy, argparse, sys, pathlib, json, time
p = argparse.ArgumentParser()
p.add_argument('--out', type=pathlib.Path, required=True); p.add_argument('--frames', type=int, default=3)
p.add_argument('--step', type=int, default=2)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render_quality as rq
s = bpy.context.scene
count = (s.frame_end - 1) // a.step + 1
picks = sorted({round(count * (k + 1) / (a.frames + 1)) for k in range(a.frames)})  # spread over the episode
markers = sorted(((m.frame, m.camera) for m in s.timeline_markers if m.camera), key=lambda x: x[0])
s.render.image_settings.file_format = 'PNG'; s.render.use_persistent_data = True
res = {}
for q in ('final', 'preview', 'eevee'):
    s.render.use_simplify = False
    plan = rq.apply(s, q, 1080, 20, tag=f'BENCH {q}')
    times = []
    for i in picks:
        f = min(s.frame_end, 1 + i * a.step); s.frame_set(f)
        cam = [c for fm, c in markers if fm <= f]
        if cam: s.camera = cam[-1]
        t0 = time.time(); plan = rq.render_still(s, a.out / f'{q}-frame-{i + 1:05d}.png', plan, 1080, 20, tag=f'BENCH {q}')
        times.append(round(time.time() - t0, 1))
        print(f'BENCH {q}: frame {i + 1} ({s.camera.name}) {times[-1]}s', flush=True)
    res[q] = dict(engine=plan['engine'], quality=plan['quality'], size=s.render.resolution_x, seconds=times,
                  mean=round(sum(times) / len(times), 1))
    print(f'BENCH {q}: mean {res[q]["mean"]}s per frame ({plan["engine"]}, {s.render.resolution_x} wide)', flush=True)
(a.out / 'bench.json').write_text(json.dumps(res, indent=1))
print('BENCH done', json.dumps(res), flush=True)
