"""Private R&D: build one GoldCandle news-team anchor (news_team.py) the same way as Grix.

Mirrors create_grix_mpfb.py step for step (MPFB CC0 base and targets, goblin stage, rig, suit, eyes,
teeth, CC0 premade hair/brows/shoes, facial targets, dress, pose, wardrobe, look) and reuses Grix's
modules unchanged, so every fix to Grix's pipeline reaches the team too. What differs per anchor
comes from news_team.ANCHORS: body macros, target weights, ear and nose strength, hair, glasses
and earrings. Colours are set later by anchor_style.py, after the newsroom materials pass.

  GC_ANCHOR=zip blender -b --python create_anchor_mpfb.py -- --out DIR
Saves DIR/grix-mpfb-face-base.blend (same file name, so build_studio.py and newsroom_grix.py run as for Grix).
"""
import bpy, argparse, sys, pathlib, json, os, importlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import news_team

ID = os.environ.get("GC_ANCHOR", "")
if ID not in news_team.ANCHORS or not news_team.ANCHORS[ID].get("build", True):
    raise SystemExit(f"GC_ANCHOR must be one of {news_team.built()}, got {ID!r}")
SPEC = news_team.ANCHORS[ID]
# grix_look reads GRIX_VARIANT at import (glasses rim size); set it before importing.
os.environ["GRIX_VARIANT"] = SPEC.get("variant", "a")

_mpfb = next(m for m in ('bl_ext.blender_org.mpfb', 'bl_ext.user_default.mpfb') if importlib.util.find_spec(m))
HumanService = importlib.import_module(_mpfb + '.services.humanservice').HumanService
TargetService = importlib.import_module(_mpfb + '.services.targetservice').TargetService
FaceService = importlib.import_module(_mpfb + '.services.faceservice').FaceService
LocationService = importlib.import_module(_mpfb + '.services.locationservice').LocationService
p = argparse.ArgumentParser(); p.add_argument('--data', type=pathlib.Path, default=pathlib.Path(LocationService.get_user_data()))
p.add_argument('--out', required=True, type=pathlib.Path)
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.out.mkdir(parents=True, exist_ok=True)
print('ANCHOR', ID, SPEC['name'], '-', SPEC['role'], flush=True)

bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
macro = TargetService.get_default_macro_info_dict()
for k in macro:
    if k.lower() in SPEC['macro']: macro[k] = SPEC['macro'][k.lower()]
print('ANCHOR macro', macro, flush=True)
base = HumanService.create_human(scale=.1, macro_detail_dict=macro); base.name = f"{SPEC['name']} / adaptable face mesh"

# Grix's final target weights (create_grix_mpfb.py v7-v9), then this anchor's overrides.
targets = {'mouth-scale-horiz-incr': 1.0, 'head-scale-vert-incr': .14, 'l-eye-scale-incr': 1.0, 'r-eye-scale-incr': 1.0,
           'l-ear-shape-pointed': 1., 'r-ear-shape-pointed': 1., 'l-ear-scale-incr': 1., 'r-ear-scale-incr': 1.,
           'l-ear-scale-vert-incr': .75, 'r-ear-scale-vert-incr': .75, 'head-scale-horiz-incr': .55, 'nose-scale-depth-incr': .55,
           'nose-scale-vert-incr': .30, 'chin-width-decr': 1.0, 'chin-height-incr': .12, 'forehead-scale-vert-incr': .26,
           'head-invertedtriangle': .70, 'chin-prominent-incr': .45, 'nose-hump-incr': .75, 'nose-point-width-decr': .25,
           'eyebrows-trans-forward': .85, 'eyebrows-angle-down': .45, 'cheek-bones-incr': .35, 'nose-nostrils-width-decr': 0.,
           'nose-scale-horiz-decr': 0., 'nose-flaring-incr': .5, 'cheek-trans-up-incr': .40, 'cheek-volume-incr': .45}
# v11 chin base (as create_grix_mpfb.py): broad prominent chin instead of the narrow point.
targets.pop('chin-width-decr', None); targets['head-invertedtriangle'] = .30; targets['chin-prominent-incr'] = 1.0
targets.update(SPEC.get('targets', {}))
used = []
for name, w in targets.items():
    if not w: continue
    path = TargetService.target_full_path(name)
    if not path: print('Missing target:', name); continue
    TargetService.load_target(base, path, weight=w); used.append(name)
print('Applied targets:', used, flush=True)

import grix_goblin
# v3 (Kevin: "dont forget the hooked chin"): Grix's WoW-style hooked chin, sized per anchor.
if SPEC.get('chin'):
    grix_goblin.CH = dict(grix_goblin.CHIN['a'], **SPEC['chin']); print('ANCHOR chin', grix_goblin.CH, flush=True)
import goblin_polish  # Dec 22 (Kevin: look like in-game WoW goblins): ears, brow, eyes, nose, teeth, hands, head, short legs
GP = goblin_polish.spec_for(ID) if goblin_polish.ON else {}
grix_goblin.goblin_shape(base, ears=SPEC['ears'], nose=SPEC['nose'] * GP.get('nose', 1.0))
import anchor_shape
anchor_shape.apply(base, SPEC)  # v2 (Kevin: too alike): own skull and ear silhouette
goblin_polish.ears(base, GP)
rig = grix_goblin.add_rig(HumanService, base)
m = bpy.data.materials.new(f"{SPEC['name']} skin"); m.use_nodes = True; bs = m.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value = (.13, .31, .065, 1); bs.inputs['Roughness'].default_value = .48; bs.inputs['Subsurface Weight'].default_value = .04
base.data.materials.clear(); base.data.materials.append(m)


def find_one(pattern):
    files = sorted(a.data.rglob(pattern)); return files[0] if files else None


suits = sorted(p for p in a.data.rglob('*.mhclo') if 'suit' in str(p).lower())
print('ANCHOR suit choices', [s.name for s in suits], flush=True)
female = SPEC['macro'].get('gender', 1) < .5
pref = ['*female_suit*.mhclo'] if female else []
suit = None
for pat in ([SPEC['suit_pattern']] if SPEC.get('suit_pattern') else []) + pref + ['*male_suit_tie_and_jacket*.mhclo', '*suit_tie_and_jacket*.mhclo', '*male_suit_3*.mhclo']:
    suit = find_one(pat)
    if suit and (female or 'female' not in suit.name.lower() or pat == SPEC.get('suit_pattern')): break
    suit = None
if not suit:
    suit = next((s for s in suits if 'female' not in s.name.lower()), None)
if not suit: raise RuntimeError('No formal suit; refuse to save or render a bare base')
print('suit:', suit, flush=True)
HumanService.add_mhclo_asset(str(suit), base, asset_type='Clothes')
for part, patterns in [('Eyes', ['*high-poly*.mhclo', '*low-poly*.mhclo', '*eyes*.mhclo']), ('Teeth', ['*teeth*.mhclo'])]:
    found = None
    for pat in patterns:
        c = sorted(p for p in a.data.rglob(pat) if part.lower() in str(p.parent).lower())
        if c: found = c[0]; break
    if found:
        try: HumanService.add_mhclo_asset(str(found), base, asset_type=part); print(part, found.name)
        except Exception as e: print('Optional asset failed', part, str(e))
    else: print('Optional asset missing', part)
hair = SPEC.get('hair')
premade = [('Eyebrows', '*mindfront_eyebrows_03*.mhclo'), ('Clothes', '*toigo_ankle_boots_male*.mhclo')]
if hair: premade.insert(0, ('Hair', '*%s*.mhclo' % hair))
for part, pat in premade:
    found = find_one(pat)
    if not found: print('PREMADE missing', pat, flush=True); continue
    try: HumanService.add_mhclo_asset(str(found), base, asset_type=part); print('PREMADE loaded', found.name, flush=True)
    except Exception as e:
        try: HumanService.add_mhclo_asset(str(found), base, asset_type='Clothes'); print('PREMADE loaded as clothes', found.name, flush=True)
        except Exception as e2: print('PREMADE failed', found.name, repr(e), repr(e2), flush=True)
FaceService.load_targets(base, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True)
names = [k.name for k in base.data.shape_keys.key_blocks]
vis = [n for n in names if n.startswith('viseme_')]
face = [n for n in names if n.startswith(('brow', 'cheek', 'eye', 'jaw', 'mouth', 'noseSneer', 'tongue')) and n not in used]
print('VIS: ', vis, 'FACE: ', len(face), flush=True)
if len(vis) != 15 or len(face) != 52 or not {'eyeBlinkLeft', 'eyeBlinkRight', 'jawOpen'} <= set(face):
    raise RuntimeError('Missing full facial targets')
(a.out / 'anchor-face-art-check.json').write_text(json.dumps(grix_goblin.face_clearance_report(base), indent=2), encoding='utf-8')
grix_goblin.dress([o for o in bpy.data.objects])
anchor_shape.pose(rig, SPEC)  # v2: per-anchor posture
import grix_wardrobe
grix_wardrobe.finish_wardrobe(base, rig)
for o in bpy.data.objects:
    if o.type == "MESH":
        for mod in o.modifiers:
            if mod.type == "ARMATURE" and mod.object == rig: mod.use_deform_preserve_volume = True

# Grix's look steps, chosen per anchor (grix_look.apply runs them all for Grix).
import grix_look as L
hd = L.Head(base)
steps = [("brows", lambda: L.premade_brows(hd, rig) or L.add_brows(hd, rig)), ("tube brows", lambda: L.tube_brows(hd, rig)),
         ("shoes", L.premade_shoes), ("teeth", lambda: L.fix_teeth(hd)), ("expressions", lambda: L.add_expressions(base)),
         ("suit details", lambda: L.suit_details(hd, rig)), ("hands", lambda: L.big_hands(rig, SPEC.get("hands", 1.22)))]
if SPEC.get('glasses'): steps.insert(2, ("glasses", lambda: L.add_glasses(hd, rig)))
if SPEC.get('earrings'): steps.insert(3, ("earrings", lambda: L.add_coin_earrings(hd, rig)))
if SPEC.get('monocle'): steps.insert(3, ("monocle and hoops", lambda: grix_goblin.gold_accessories(base, rig)))
for label, step in steps:
    try: step(); print('ANCHOR look step', label, 'ok', flush=True)
    except Exception as e:
        import traceback; traceback.print_exc(); print('ANCHOR look step', label, 'FAILED', repr(e), flush=True)
for line in L.LOG: print('LOOK', line, flush=True)
goblin_polish.teeth(GP); goblin_polish.hands(rig, GP); goblin_polish.legs(rig, GP); goblin_polish.head(rig, GP)
scene = bpy.context.scene
scene['status'] = 'private R&D: GoldCandle news team preview, not broadcast-approved'
scene['host'] = SPEC['name']; scene['anchor_id'] = ID
scene['source'] = 'MPFB CC0 core assets and formal suit packs'
bpy.ops.wm.save_as_mainfile(filepath=str(a.out / 'grix-mpfb-face-base.blend'))
print('SAVED MODEL: ', a.out / 'grix-mpfb-face-base.blend', flush=True)
goblin_polish.body_stills(rig, ID)  # only with GOBLIN_BODY_STILLS set; after the save, so nothing is added to the model
