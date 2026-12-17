"""Apply genuine Rhubarb cue timings to MPFB facial shape keys; private R&D."""
import argparse, json, math, pathlib, sys
import bpy
p=argparse.ArgumentParser();p.add_argument('--cues',required=True,type=pathlib.Path);p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
base=next((o for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks),None)
if base is None:raise RuntimeError('No viseme-enabled deformable face')
keys=base.data.shape_keys.key_blocks
# Rhubarb is coarser than phoneme labels; map each mouth family to an OVR pose.
mapping={'X':'sil','A':'PP','B':'DD','C':'E','D':'aa','E':'O','F':'U','G':'FF','H':'TH'}
vis=[keys['viseme_'+x] for x in set(mapping.values())]
d=json.loads(a.cues.read_text());cues=d['mouthCues'];assert cues
scene=bpy.context.scene;scene.render.fps=30;fps=scene.render.fps;last=0
# One keyframe per pose, with the previous shape retained until a short approach.
def pose(frame,label,weight):
    target=mapping[label]
    for key in vis:
        key.value=weight if key.name=='viseme_'+target and label!='X' else 0.
        key.keyframe_insert('value',frame=frame)
previous='X'
for c in cues:
    t=float(c['start']);e=float(c['end']);label=c['value']
    if t<last-.001 or e<=t or label not in mapping or not math.isfinite(t+e):raise ValueError('Invalid cue')
    f=round(t*fps)+1;end=max(f,round(e*fps))
    pose(max(1,f-1),previous,.85);pose(f,label,.85);pose(end,label,.85)
    previous=label;last=e
# Blink at long pauses, plus no blinks during the first/last frame.
for name in ('!ex-eyeBlinkLeft','!ex-eyeBlinkRight','eyeBlinkLeft','eyeBlinkRight'):
    if name in keys:
        k=keys[name]
        for frame,value in [(1,0),(max(3,round(last*fps*.40)-2),0),(max(4,round(last*fps*.40)),.92),(max(5,round(last*fps*.40)+3),0),(math.ceil(last*fps),0)]:
            k.value=value;k.keyframe_insert('value',frame=frame)
scene.frame_start=1;scene.frame_end=math.ceil(last*fps);scene.frame_set(1)
scene['speech_cue_count']=len(cues);scene['status']='private R&D; mouth keys from real speech, visual review required'
bpy.ops.wm.save_as_mainfile(filepath=str(a.out.resolve()))
print('Animated',len(cues),'real cues across',scene.frame_end,'frames; maps',len(vis),'visemes',flush=True)
