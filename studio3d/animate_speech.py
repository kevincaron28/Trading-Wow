"""Apply recognized Rhubarb viseme timings to the original 3D test model.
Not yet production-quality: independent mesh mouth controls need replacement
with a sculpted deforming face rig before approved public videos.
blender -b studio.blend --python animate_speech.py -- --cues cues.json --out result.blend
"""
import bpy, argparse, sys, json, math
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--cues',required=True);p.add_argument('--out',required=True);p.add_argument('--render',action='store_true');p.add_argument('--frames',default='');p.add_argument('--size',type=int,default=1080);p.add_argument('--cpu',action='store_true');p.add_argument('--fps',type=int,default=30)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
data=json.loads(Path(a.cues).read_text());cues=data['mouthCues']
if not cues:raise ValueError('No mouth cues found')
mouth=bpy.data.objects['MOUTH_CTL'];lower=bpy.data.objects['Lower lip'];head=bpy.data.objects['HEAD_CTL']
teeth=bpy.data.objects['Upper teeth']
for o in (mouth,lower,head,teeth):o.animation_data_clear()
scene=bpy.context.scene;scene.render.fps=a.fps;fps=scene.render.fps
# Width/open mapping for the nine Rhubarb shapes: lips together, teeth,
# vowels, round/pursed lips, lip/teeth contact, tongue, silence.
shapes={'A':(.22,.012),'B':(.23,.046),'C':(.215,.10),'D':(.21,.145),'E':(.135,.095),'F':(.09,.075),'G':(.20,.026),'H':(.19,.075),'X':(.23,.038)}
last_end=0;prev="X"
def apply(f,key):
    w,h=shapes[key];mouth.scale.x=w;mouth.scale.z=h
    lower.location.z=-.155-(h-.038)*.55
    mouth.keyframe_insert(data_path='scale',frame=f)
    lower.keyframe_insert(data_path='location',frame=f)
    teeth.scale.z=.026 if key not in 'AFX' else .009
    teeth.keyframe_insert(data_path='scale',frame=f)
for c in cues:
    start,end,key=float(c['start']),float(c['end']),c['value']
    if not math.isfinite(start+end) or start<last_end-.001 or end<=start or key not in shapes:raise ValueError(f'Invalid cue {c}')
    frame=round(start*fps)+1;stop=max(frame,round(end*fps))
    if frame>1:apply(frame-1,key if start==0 else prev)
    apply(frame,key);apply(stop,key);last_end=end;prev=key
for o in (mouth,lower,teeth):
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
scene.frame_start=1;scene.frame_end=max(1,math.ceil(last_end*fps));scene.frame_set(1)
scene['speech_cues']='Rhubarb input; test only';scene['status']='R&D ONLY — not production approved'
# Subtle broadcaster motion, not a head movement driven by syllables.
for f,pose in [(1,0),(max(2,round(scene.frame_end*.33)),.04),(max(3,round(scene.frame_end*.7)),-.025),(scene.frame_end,0)]:
    head.rotation_euler.y=pose;head.keyframe_insert(data_path='rotation_euler',frame=f)
scene.render.resolution_x=a.size;scene.render.resolution_y=round(a.size*16/9);scene.render.resolution_percentage=100
if a.cpu:
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=12;scene.cycles.use_denoising=False
else:
    scene.render.engine='BLENDER_EEVEE_NEXT'
bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.out).resolve()))

if a.render:
    target=Path(a.frames).resolve();target.mkdir(parents=True,exist_ok=True)
    scene.render.image_settings.file_format='PNG';scene.render.filepath=str(target)+'/frame_'
    bpy.ops.render.render(animation=True)
