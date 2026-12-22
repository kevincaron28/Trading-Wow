"""Private R&D: original Grix using MPFB CC0 base/targets, not WoW assets.
Run in Blender with MPFB 2.0.18 enabled and its CC0 packs installed.
"""
import bpy, argparse, sys, pathlib, math, json
from mathutils import Vector
import importlib
# MPFB installs as blender_org (Extensions site, Kevin's PC) or user_default (zip install, CI).
_mpfb=next(m for m in ('bl_ext.blender_org.mpfb','bl_ext.user_default.mpfb') if importlib.util.find_spec(m))
HumanService=importlib.import_module(_mpfb+'.services.humanservice').HumanService
TargetService=importlib.import_module(_mpfb+'.services.targetservice').TargetService
FaceService=importlib.import_module(_mpfb+'.services.faceservice').FaceService
LocationService=importlib.import_module(_mpfb+'.services.locationservice').LocationService
p=argparse.ArgumentParser();p.add_argument('--data',type=pathlib.Path,default=pathlib.Path(LocationService.get_user_data()));p.add_argument('--out',required=True,type=pathlib.Path);p.add_argument('--render',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
macro=TargetService.get_default_macro_info_dict();print('Default macro',macro,flush=True)
for k in macro:
    if k.lower()=='gender':macro[k]=.92
    if k.lower()=='age':macro[k]=.72
    if k.lower()=='muscle':macro[k]=.30  # v10: slighter body under the big head
    if k.lower()=='weight':macro[k]=.50
base=HumanService.create_human(scale=.1,macro_detail_dict=macro);base.name='Grix GoldCandle / adaptable face mesh'
targets={'mouth-scale-horiz-incr':.90,'head-scale-vert-incr':.14,'l-eye-scale-incr':.95,'r-eye-scale-incr':.95,'l-ear-shape-pointed':1.,'r-ear-shape-pointed':1.,'l-ear-scale-incr':1.,'r-ear-scale-incr':1.,'l-ear-scale-vert-incr':.75,'r-ear-scale-vert-incr':.75,'head-scale-horiz-incr':.72,'nose-scale-depth-incr':.55,'nose-scale-vert-incr':.08,'chin-width-decr':.46,'chin-height-incr':.22,'forehead-scale-vert-incr':.26,
         # Goblin v7 (Claude, Dec 18; Kevin: still reads human and squarish): narrow pointed chin, wide cranium,
         # hooked longer nose, heavy forward brow ridge. Missing names in an MPFB pack are skipped and logged.
         'head-invertedtriangle':.70,'chin-prominent-incr':.45,'nose-hump-incr':.75,'nose-point-width-decr':.40,'eyebrows-trans-forward':.85,'eyebrows-angle-down':.45,'cheek-bones-incr':.35}
targets['chin-width-decr']=1.0;targets['chin-height-incr']=.40;targets['nose-scale-vert-incr']=.30;targets['head-scale-horiz-incr']=.55
# Goblin v8 (Claude, Dec 18; Kevin: best, most fun goblin that stands out): wider grin, bigger eyes, slimmer pointed nose tip.
targets['mouth-scale-horiz-incr']=1.0;targets['l-eye-scale-incr']=1.0;targets['r-eye-scale-incr']=1.0;targets['nose-point-width-decr']=1.0;targets['nose-nostrils-width-decr']=.60;targets['nose-scale-horiz-decr']=.45
# v9: shorter, cuter lower face (still pointed) so the eyes and grin carry the face.
targets['chin-height-incr']=.12;targets['nose-point-width-decr']=.25;targets['nose-nostrils-width-decr']=0.;targets['nose-scale-horiz-decr']=0.;targets['nose-flaring-incr']=.5;targets['cheek-trans-up-incr']=.40;targets['cheek-volume-incr']=.45
# v11 (Kevin, Dec 18 9 AM: "the chin looks like a small point, not a chin"): drop the narrow chin and soften the
# inverted-triangle head; a broad, round, prominent chin like ChatGPT's sheet. One try per look-dev variant.
import os as _os2
_CHIN={'a':dict(wide=0.,tri=.30,prom=1.0),'b':dict(wide=.70,tri=.10,prom=.70),'c':dict(wide=.60,tri=.10,prom=1.0)}.get(_os2.environ.get('GRIX_VARIANT','a'),None) or dict(wide=0.,tri=.30,prom=1.0)  # other variants keep the 'a' chin
targets.pop('chin-width-decr',None);targets['chin-width-incr']=_CHIN['wide'];targets['head-invertedtriangle']=_CHIN['tri'];targets['chin-prominent-incr']=_CHIN['prom']
print('V11 chin targets',_CHIN,flush=True)
used=[]
for name,w in targets.items():
    path=TargetService.target_full_path(name)
    if not path:print('Missing target:',name);continue
    TargetService.load_target(base,path,weight=w);used.append(name)
print('Applied targets:',used,flush=True)
# Grix v2 (Claude, continuing ChatGPT's next steps): goblin ears/nose shape key and MPFB rig,
# both before clothes/eyes/hair so MPFB fits and rigs them to the new head.
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import grix_goblin
import goblin_polish  # Dec 22 (Kevin: look like in-game WoW goblins): ears, brow, eyes, nose, teeth, hands, head
_GP=goblin_polish.spec_for('grix') if goblin_polish.ON else {}
grix_goblin.goblin_shape(base,ears=1.75,nose=2.05*_GP.get('nose',1.0))  # v11: ChatGPT sheet: huge broad ears, long droopy nose
goblin_polish.ears(base,_GP)
rig=grix_goblin.add_rig(HumanService,base)
# The base material is our own, but the core mesh and morphs are CC0.
m=bpy.data.materials.new('Grix olive green skin');m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.13,.31,.065,1);bs.inputs['Roughness'].default_value=.48;bs.inputs['Subsurface Weight'].default_value=.04
base.data.materials.clear();base.data.materials.append(m)
def find_one(pattern):
    files=sorted(a.data.rglob(pattern));return files[0] if files else None
suit=find_one('*male_suit_tie_and_jacket*.mhclo') or find_one('*suit_tie_and_jacket*.mhclo') or find_one('*male_suit_3*.mhclo')
if not suit:
    suits=sorted(p for p in a.data.rglob('*.mhclo') if 'suit' in str(p).lower() and 'female' not in str(p).lower())
    suit=suits[0] if suits else None
if not suit:raise RuntimeError('No formal suit; refuse to save or render a bare base')
print('suit:',suit,flush=True)
HumanService.add_mhclo_asset(str(suit),base,asset_type='Clothes')
# MPFB geometry assets vary by installed pack. Load explicitly only if available.
for part,patterns in [('Eyes',['*high-poly*.mhclo','*low-poly*.mhclo','*eyes*.mhclo']),('Teeth',['*teeth*.mhclo']),]:  # v7: no human haircut or eyebrow cards; Grix is a bald goblin with a sculpted brow ridge
    found=None
    for pat in patterns:
        candidates=sorted(p for p in a.data.rglob(pat) if part.lower() in str(p.parent).lower())
        if candidates:found=candidates[0];break
    if found:
        try:HumanService.add_mhclo_asset(str(found),base,asset_type=part);print(part,found.name)
        except Exception as e:print('Optional asset failed',part,str(e))
    else:print('Optional asset missing',part)
# v11 (Dec 18): CC0 premade parts from the official MakeHuman packs (glasses01, eyebrows01, shoes01), fitted and
# rigged by MPFB like the suit. grix_look.py recolours them (gold wire glasses, black brows, dark shoes) and only
# builds its own glasses/brows if these are missing.
import os as _os
_HAIR={'a':'short04','b':'short04','c':'short04','d':'short04'}.get(_os.environ.get('GRIX_VARIANT','a'),'short04')  # look-dev variants (g1, h1...) keep Kevin's pick
print('PREMADE hair choices', sorted({p.name for p in a.data.rglob('*.mhclo') if 'hair' in str(p).lower()}), flush=True)
if not find_one('*%s*.mhclo'%_HAIR): _HAIR='short02'
for part,pat in [('Hair','*%s*.mhclo'%_HAIR),('Clothes','*toigo_round_glasses*.mhclo'),('Eyebrows','*mindfront_eyebrows_03*.mhclo'),('Clothes','*toigo_ankle_boots_male*.mhclo')]:
    found=find_one(pat)
    if not found: print('PREMADE missing',pat,flush=True); continue
    try: HumanService.add_mhclo_asset(str(found),base,asset_type=part); print('PREMADE loaded',found.name,flush=True)
    except Exception as e:
        try: HumanService.add_mhclo_asset(str(found),base,asset_type='Clothes'); print('PREMADE loaded as clothes',found.name,flush=True)
        except Exception as e2: print('PREMADE failed',found.name,repr(e),repr(e2),flush=True)
FaceService.load_targets(base,load_microsoft_visemes=False,load_meta_visemes=True,load_arkit_faceunits=True)
names=[k.name for k in base.data.shape_keys.key_blocks];vis=[n for n in names if n.startswith('viseme_')];face=[n for n in names if n.startswith(('brow','cheek','eye','jaw','mouth','noseSneer','tongue')) and n not in used]
print('ALL SHAPE KEYS:',names,flush=True)
print('VIS: ',vis,'FACE: ',len(face),flush=True)
if len(vis)!=15 or len(face)!=52 or not {'eyeBlinkLeft','eyeBlinkRight','jawOpen'}<=set(face):raise RuntimeError('Missing full facial targets')
# Record an inspectable proxy for every facial target without modifying the driver.
qa = grix_goblin.face_clearance_report(base)
(a.out / 'grix-face-art-check.json').write_text(json.dumps(qa, indent=2), encoding='utf-8')
grix_goblin.dress([o for o in bpy.data.objects])
grix_goblin.anchor_pose(rig)
import grix_wardrobe
grix_wardrobe.finish_wardrobe(base, rig)
# Keep shoulder volume on the base and all weighted wardrobe meshes.
for o in bpy.data.objects:
    if o.type == "MESH":
        for mod in o.modifiers:
            if mod.type == "ARMATURE" and mod.object == rig: mod.use_deform_preserve_volume=True
# v11 (Kevin, Dec 18: match ChatGPT's pictures): hair, brows, round gold glasses, coin earrings, gold tooth,
# five expression keys, purple vest/trim/buttons/pocket square, bigger hands. Replaces v8 hoops and monocle.
import grix_look
grix_look.apply(base, rig)
goblin_polish.teeth(_GP);goblin_polish.hands(rig,_GP);goblin_polish.head(rig,_GP);goblin_polish.ear_clean(base)
# Do not render or publish bare/missing clothing; private model only.
scene=bpy.context.scene;scene['status']='private R&D: original MPFB facial base not broadcast-approved';scene['host']='Grix GoldCandle';scene['source']='MPFB CC0 core assets and formal suit packs'
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'grix-mpfb-face-base.blend'))
print('SAVED MODEL: ',a.out/'grix-mpfb-face-base.blend',flush=True)
goblin_polish.body_stills(rig,'grix')  # only with GOBLIN_BODY_STILLS set; after the save, so nothing is added to the model

