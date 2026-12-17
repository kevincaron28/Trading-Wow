"""Private art-only inspection of fresh Grix builds. No edits to source blend or performance code.

Usage: blender -b model.blend --python-exit-code 1 --python validate_grix_art.py -- --out NEW_FOLDER
Writes a JSON report and low-resolution front/three-quarter stills of neutral,
open-vowel, labiodental and smile poses; these are isolated stress poses, not
validated lip synchronization. Assumes MPFB's default rig and 15 Meta / 52 ARKit.
"""
import argparse
import json
import math
import pathlib
import sys
import bpy
import numpy as np
from mathutils import Vector

p=argparse.ArgumentParser()
p.add_argument('--out',required=True,type=pathlib.Path)
p.add_argument('--size',type=int,default=360)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out.mkdir(parents=True,exist_ok=True)
if list(a.out.iterdir()):
    raise RuntimeError('Use an empty output directory for reproducible art QA')
s=bpy.context.scene
base=next(o for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
keys=base.data.shape_keys.key_blocks
rig=base.parent
if rig is None or rig.type!='ARMATURE':
    raise RuntimeError('Missing MPFB body rig')
required={'head','neck01','upperarm01.L','upperarm01.R','lowerarm01.L','lowerarm01.R'}
missing=required-set(rig.pose.bones.keys())
if missing: raise RuntimeError(f'Missing required bones: {missing}')
vis=[k.name for k in keys if k.name.startswith('viseme_')]
face=[k.name for k in keys if k.name.startswith(('brow','cheek','eye','jaw','mouth','noseSneer','tongue')) and '-' not in k.name]
if len(vis)!=15 or len(face)!=52: raise RuntimeError(f'Missing expression controls: {len(vis)} visemes, {len(face)} face keys')
report={'kind':'private art stress poses, not motion or lip-sync validation','bones':len(rig.data.bones),'visemes':len(vis),'face_keys':len(face),'meshes':[],'poses':[]}
for o in bpy.data.objects:
    if o.type=='MESH':
        if o==base or o.parent==rig or o.parent==base:
            rigged=any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)
            report['meshes'].append({'name':o.name,'vertices':len(o.data.vertices),'armature':rigged})
def coords(key):
    x=np.empty(len(base.data.vertices)*3,dtype=np.float64)
    key.data.foreach_get('co',x)
    return x.reshape(-1,3)
basis=coords(keys[0])
for name in vis+face:
    k=keys[name]
    delta=coords(k)-coords(k.relative_key)
    if not np.isfinite(delta).all():
        raise RuntimeError(f'Invalid facial deformation {name}')
    if name != 'viseme_sil' and np.max(np.linalg.norm(delta,axis=1))<1e-7:
        report.setdefault('empty_non_silent_keys',[]).append(name)
# Compare actual mapped nose and upper-lip regions using source morph displacement,
# rather than assuming exact topology indices. Separation is an approximate landmark
# signal only; the face can still self-intersect elsewhere, so inspect rendered views.
nosekey=keys.get('nose-scale-depth-incr')
lipkeys=[keys.get('mouthUpperUpLeft'),keys.get('mouthUpperUpRight')]
def region(kk):
    ds=[np.linalg.norm(coords(k)-coords(k.relative_key),axis=1) for k in kk if k is not None]
    w=np.maximum.reduce(ds)
    return np.flatnonzero(w>max(w.max()*.28,1e-6))
noseids=region([nosekey]);lipids=region(lipkeys)
shared=np.intersect1d(noseids,lipids)
noseids=np.setdiff1d(noseids,shared);lipids=np.setdiff1d(lipids,shared)
if len(noseids)==0 or len(lipids)==0: raise RuntimeError('No distinct nose and lip landmark regions')
report['landmarks']={'nose_vertices':len(noseids),'lip_vertices':len(lipids),'excluded_overlap':len(shared)}
def evaluated():
    bpy.context.view_layer.update()
    ev=base.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me=ev.to_mesh()
    arr=np.array([tuple(ev.matrix_world@v.co) for v in me.vertices])
    ev.to_mesh_clear()
    return arr
def raw_mixed():
    arr=basis.copy()
    for k in keys[1:]:
        if k.value and not k.mute:
            arr += k.value*(coords(k)-coords(k.relative_key))
    return arr
for name in vis+face: keys[name].value=0
# Jaw/eye and mouth values are purely illustrative stress poses; never saved to model.
neutral=raw_mixed()
verts=evaluated()
top=verts[:,2].max()
H=top-verts[:,2].min()
# Add an isolated art inspection stage; avoid modifying actual set/camera from the repo.
s.render.engine='BLENDER_EEVEE_NEXT'
s.render.resolution_x=a.size;s.render.resolution_y=round(a.size*16/9)
s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
s.world.color=(.008,.012,.020)
s.view_settings.view_transform='AgX';s.view_settings.exposure=-.35
for o in list(bpy.data.objects):
    if o.type in {'LIGHT','CAMERA'}:bpy.data.objects.remove(o,do_unlink=True)
target=Vector((0,-.09,top-H*.064))
def light(name,loc,power,size,col):
    bpy.ops.object.light_add(type='AREA',location=loc)
    l=bpy.context.object;l.name=name;l.data.energy=power;l.data.color=col;l.data.size=size
    l.rotation_euler=(target-l.location).to_track_quat('-Z','Y').to_euler()
light('QA soft key',(-.55,-.72,target.z+.45),45,.72,(1,.89,.76))
light('QA fill',(.51,-.68,target.z+.13),15,.65,(.71,.84,1))
light('QA rim',(.22,.37,target.z+.30),20,.5,(.75,.88,1))
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam;cam.data.lens=55
poses=[
    ('neutral',{}),
    ('vowel-aa',{'viseme_aa':.82,'jawOpen':.35}),
    ('labiodental-ff',{'viseme_FF':.8}),
    ('vowel-e',{'viseme_E':1.0,'jawOpen':.25}),
    ('rhotic-rr',{'viseme_RR':1.0,'jawOpen':.20}),
    ('blink',{'eyeBlinkLeft':1.0,'eyeBlinkRight':1.0}),
    ('smile',{'mouthSmileLeft':.55,'mouthSmileRight':.55,'browOuterUpLeft':.25,'browOuterUpRight':.25}),
]
for label,vals in poses:
    for name in vis+face: keys[name].value=vals.get(name,0)
    cur=raw_mixed()
    moved=np.linalg.norm(cur-neutral,axis=1)
    # Sample nose/lip mapped regions in neutral local coordinates to detect gross art collisions.
    ns=cur[noseids];ls=cur[lipids]
    sep=float(np.min(np.linalg.norm(ns[:,None,:]-ls[None,:,:],axis=2)))
    report['poses'].append({'name':label,'changed_vertices':int((moved>1e-5).sum()),'max_displacement_m':round(float(moved.max()),5),'approx_nose_lip_nearest_m':round(sep,5)})
    for shot,offset in [('front',(0,-.95,.02)),('three-quarter',(.38,-.88,.02))] if label in ('neutral','vowel-aa','vowel-e','rhotic-rr') else [('front',(0,-.95,.02))]:
        cam.location=target+Vector(offset);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
        s.render.filepath=str((a.out/f'{label}-{shot}.png').resolve())
        bpy.ops.render.render(write_still=True)
        print('QA_STILL',label,shot,flush=True)
(a.out/'art-qa.json').write_text(json.dumps(report,indent=2)+'\n')
print('QA_REPORT',json.dumps(report),flush=True)
