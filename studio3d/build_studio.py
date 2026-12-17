"""Original GoldCandle 3D studio R&D. Not a production-ready character.
Run: blender -b --factory-startup -t 4 --python build_studio.py -- --out ./studio-output
"""
import bpy, math, argparse, sys, json
from pathlib import Path
from mathutils import Vector
args=argparse.ArgumentParser()
args.add_argument('--out',default='studio-output')
args.add_argument('--size',type=int,default=540)
args.add_argument('--no-render',action='store_true')
args.add_argument('--cpu',action='store_true',help='Render a CPU-safe preview with Cycles')
args.add_argument('--episode',type=Path,help='Validated episode JSON; replaces placeholder display')
args.add_argument('--keep-host',action='store_true',help='Build the set around the MPFB Grix already in the opened .blend (skips the primitive host)')
a=args.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
episode=json.loads(a.episode.read_text()) if a.episode else None
if not a.keep_host:bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
else:
    for o in [o for o in bpy.data.objects if o.type in ('CAMERA','LIGHT') or o.name.startswith(('Studio wall','Gold vertical trim','Anchor desk','Desk gold edge'))]:bpy.data.objects.remove(o,do_unlink=True)
def mat(name,c,metal=0,rough=.4,emit=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    if emit:p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=emit
    return m
navy=mat('Midnight navy',(.016,.034,.062),.35,.29)
navy2=mat('Dark blue fabric',(.025,.065,.115),0,.65)
gold=mat('Brushed brass',(.88,.46,.08),.72,.24)
floor=mat('Polished slate',(.025,.045,.06),.4,.22)
wall=mat('Studio acoustic panel',(.037,.073,.108),.2,.55)
screen=mat('Screen substrate',(.008,.025,.045),.1,.36)
blue=mat('Backlit cyan',(.08,.5,.72),.1,.35,1.7)
lightgold=mat('Gold light strip',(.96,.52,.1),.1,.35,2)
white=mat('Screen text',(.83,.93,1),0,.45,.8)
green=mat('Positive tick',(.065,.6,.32),0,.36,1.1)
red=mat('Negative tick',(.8,.12,.12),0,.35,.7)
skin=mat('Olive goblin skin',(.115,.28,.047),0,.48)
earinner=mat('Warm ear cartilage',(.25,.15,.058),0,.6)
skinshade=mat('Deep skin',(.065,.14,.028),0,.57)
ivory=mat('Teeth and shirt',(.91,.92,.84),0,.43)
iris=mat('Amber iris',(.95,.49,.07),.15,.3)
black=mat('Pupil and mouth',(.018,.009,.012),0,.4)
hair=mat('Charcoal hair',(.045,.04,.028),0,.58)
def use(o,m):o.data.materials.append(m);return o
def cube(n,loc,scale,m,bev=.03):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=n;o.dimensions=scale;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bev:
        mod=o.modifiers.new('Rounded edges','BEVEL');mod.width=bev;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return use(o,m)
def ell(n,loc,scale,m,parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20,location=loc);o=bpy.context.object;o.name=n;o.scale=scale
    for p in o.data.polygons:p.use_smooth=True
    if parent:
        bpy.context.view_layer.update();w=o.matrix_world.copy();o.parent=parent;o.matrix_world=w
    return use(o,m)
def rod(n,p,q,r,m):
    p,q=Vector(p),Vector(q);bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=r,depth=(q-p).length,location=(p+q)/2);o=bpy.context.object;o.name=n;o.rotation_euler=(q-p).to_track_quat('Z','Y').to_euler()
    return use(o,m)
def txt(n,body,loc,size,m):
    cu=bpy.data.curves.new(n,'FONT');cu.body=body;cu.align_x='CENTER';cu.size=size;cu.extrude=.001
    for path in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','C:/Windows/Fonts/arialbd.ttf'):
        if Path(path).exists():cu.font=bpy.data.fonts.load(path);break
    ob=bpy.data.objects.new(n,cu);bpy.context.collection.objects.link(ob);ob.location=loc;ob.rotation_euler=(math.pi/2,0,0);return use(ob,m)
def line(n,points,m,r=.025):
    cu=bpy.data.curves.new(n,'CURVE');cu.dimensions='3D';cu.bevel_depth=r;cu.bevel_resolution=3
    sp=cu.splines.new('POLY');sp.points.add(len(points)-1)
    for p,v in zip(sp.points,points):p.co=(*v,1)
    ob=bpy.data.objects.new(n,cu);bpy.context.collection.objects.link(ob);return use(ob,m)
def parent(o,p):
    bpy.context.view_layer.update();w=o.matrix_world.copy();o.parent=p;o.matrix_world=w;return o
def pivot(n,loc):
    o=bpy.data.objects.new(n,None);bpy.context.collection.objects.link(o);o.location=loc;return o
# Physical newsroom set: actual geometry, light bars, independent cameras.
cube('Studio floor',(0,0,-.12),(16,16,.24),floor)
cube('Central wall',(0,3,3.9),(12,.3,8),navy,.1)
cube('Upper dark panel',(0,2.81,6.4),(12,.16,2.5),navy,.04)
for side in (-1,1):
    panel=cube('Angled side wall',(side*4.4,1.9,2.6),(3.9,.25,5.4),navy,.04);panel.rotation_euler.z=side*.33
    for i in range(5):cube('Vertical architectural strip',(side*(2.55+i*.34),2.76,2.65),(.09,.1,5.2),gold,.015)
cube('Upper display frame',(0,2.77,4.6),(7.4,.3,.92),navy,.12)
cube('Gold top trim',(0,2.56,5.02),(7.4,.07,.055),lightgold,.015)
txt('Network wordmark','GOLDCANDLE',(0,2.52,4.58),.52,white)
txt('Network subtitle','MARKET NEWS',(0,2.52,4.26),.22,lightgold)
cube('Market video wall',(0,2.75,2.63),(7.4,.24,2.8),screen,.09)
for z in (1.65,2.05,2.45,2.85,3.25,3.65):cube('Grid line',(0,2.60,z),(7.0,.018,.009),wall,.001)
for x in (-3,-2,-1,0,1,2,3):cube('Grid line',(x,2.6,2.65),(.009,.018,2.2),wall,.001)
# Only exact verified observations may appear as news. Decorative chart is omitted.
if episode:
    story=episode['scenes'][0]
    txt('Market headline',story['metric'],(0,2.48,3.65),.49,green if story.get('tone')=='up' else red)
    txt('Market item',story['title'][:60],(0,2.48,3.30),min(.25,8.5/max(1,len(story['title']))),white)
    txt('Date and market',episode['date']+' / '+episode['house'],(0,2.48,3.03),.15,white)
else:
    txt('Placeholder label','PRIVATE STUDIO TEST',(0,2.48,3.65),.27,white)
    txt('Display disclaimer','NO LIVE DATA',(0,2.48,3.35),.19,blue)
# Desk layered accents.
cube('Desk pedestal',(0,-.92,.55),(3.7,1.12,1.1),navy,.16)
cube('Desk facade',(0,-1.52,.62),(3.9,.16,.85),wall,.11)
cube('Desk fascia inset',(0,-1.64,.65),(3.48,.08,.58),navy,.09)
cube('Desk light',(0,-1.70,.92),(3.55,.035,.04),lightgold,.012)
cube('Desk counter',(0,-1.02,1.14),(4.12,1.46,.17),navy,.12)
cube('Desk counter trim',(0,-1.02,1.095),(4.17,1.5,.055),gold,.08)
txt('Desk logo','GC  /  MARKET DESK',(0,-1.72,.59),.23,white)
if not a.keep_host:
    # Original modular 3D goblin proof, not an extracted game model.
    host=pivot('Grix GoldCandle / prototype host',(0,0,0))
    head=pivot('HEAD_CTL',(0,0,2.58));parent(head,host)
    parent(ell('Tailored blazer torso',(0,.04,1.71),(.72,.38,.72),navy2),host)
    parent(ell('Shirt panel',(0,-.285,1.91),(.33,.095,.48),ivory),host)
    for sign in (-1,1):
        lap=ell('Gold-edged lapel',(sign*.28,-.32,1.96),(.16,.075,.43),navy);lap.rotation_euler.y=-sign*.40;parent(lap,host)
        sleeve=ell('Sleeve',(sign*.60,-.02,1.56),(.23,.25,.46),navy2);sleeve.rotation_euler.y=sign*.3;parent(sleeve,host)
        parent(ell('Forearm',(sign*.56,-.4,1.30),(.21,.42,.17),navy2),host)
        parent(ell('Hand',(sign*.48,-.82,1.27),(.19,.22,.11),skin),host)
    parent(ell('Tie knot',(0,-.402,2.05),(.10,.045,.105),gold),host)
    parent(ell('Tie blade',(0,-.395,1.81),(.085,.04,.24),gold),host)
    parent(ell('Neck',(0,0,2.13),(.24,.25,.33),skin),host)
    ell('Cranium',(0,.01,2.83),(.54,.43,.59),skin,head)
    ell('Jaw',(0,-.08,2.49),(.39,.34,.30),skin,head)
    ell('Nose bridge',(0,-.41,2.78),(.17,.19,.19),skin,head)
    ell('Nose tip',(0,-.59,2.68),(.145,.19,.115),skin,head)
    for sign in (-1,1):
        ell('Cheek',(sign*.32,-.31,2.63),(.195,.135,.175),skin,head)
        ear=ell('Pointed ear',(sign*.67,.01,2.88),(.43,.11,.145),skin,head);ear.rotation_euler.y=-sign*.46
        e=ell('Inner ear',(sign*.73,-.086,2.91),(.29,.037,.075),earinner,head);e.rotation_euler.y=-sign*.46
        ell('Eye socket',(sign*.245,-.402,2.90),(.18,.104,.106),skinshade,head)
        ell('Sclera',(sign*.245,-.47,2.90),(.13,.075,.078),ivory,head)
        ell('Iris',(sign*.245,-.549,2.9),(.052,.026,.056),iris,head)
        ell('Pupil',(sign*.245,-.577,2.90),(.026,.011,.032),black,head)
        ell('Eye glint',(sign*.245-.018,-.588,2.93),(.015,.007,.015),ivory,head)
        brow=ell('Brow',(sign*.24,-.44,3.05),(.205,.085,.058),skinshade,head);brow.rotation_euler.y=sign*.13
        ell('Sideburn',(sign*.49,.015,3.05),(.13,.25,.23),hair,head)
    ell('Hair cap',(0,.12,3.14),(.53,.41,.27),hair,head)
    for i in range(5):
        lock=ell('Swept pompadour',(-.29+i*.12,-.16,3.35),(.14,.27,.12),hair,head);lock.rotation_euler.y=-.35
    mouth=ell('MOUTH_CTL',(0,-.435,2.47),(.235,.067,.065),black,head)
    lower=ell('Lower lip',(0,-.457,2.425),(.23,.07,.035),skinshade,head)
    teeth=ell('Upper teeth',(0,-.48,2.486),(.19,.03,.026),ivory,head)
# Reusable camera and lighting.
def camera(name,loc,target,focal):
    bpy.ops.object.camera_add(location=loc);o=bpy.context.object;o.name=name;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();o.data.lens=focal;return o
def light(name,loc,target,power,size,color):
    bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.shape='DISK';o.data.size=size;o.data.color=color;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
cam=camera('CAM_01 / Anchor wide',(0,-10.4,3.1),(0,0,2.65),48)
camera('CAM_02 / Presenter close',(0,-7.9,3.4),(0,0,2.65),62)
light('Key',(-3,-4,6),(0,0,2.5),700,4,(1,.86,.64))
light('Fill',(3,-3,4),(0,0,2.5),460,4,(.62,.8,1))
light('Rim',(0,2,5),(0,0,2.5),950,3,(.42,.68,1))
light('Backdrop',(0,0,5),(0,3,3),120,5,(.45,.62,1))
scene=bpy.context.scene;scene.camera=cam;scene.render.engine='BLENDER_EEVEE_NEXT';scene.eevee.taa_render_samples=32
scene.render.resolution_x=a.size;scene.render.resolution_y=round(a.size*16/9);scene.render.resolution_percentage=100;scene.render.fps=30;scene.frame_start=1;scene.frame_end=120
scene.world.color=(.045,.045,.045);scene.view_settings.view_transform='AgX'
if a.cpu:
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=32;scene.cycles.use_denoising=False
if not a.keep_host:
    # Test movement only, intentionally not presented as speech sync.
    for f,op,tilt in [(1,.065,0),(30,.12,.035),(55,.055,-.035),(80,.095,.025),(120,.065,0)]:
        mouth.scale.z=op;mouth.keyframe_insert(data_path='scale',frame=f)
        lower.location.z=-.155-(op-.065)*.4;lower.keyframe_insert(data_path='location',frame=f)
        head.rotation_euler.z=tilt;head.keyframe_insert(data_path='rotation_euler',frame=f)
scene.frame_set(1);scene['status']='R&D ONLY — no production approval';scene['host']='Grix GoldCandle'
scene.render.image_settings.file_format='PNG';scene.render.filepath=str(out/'studio-preview.png')
bpy.ops.wm.save_as_mainfile(filepath=str(out/'goldcandle-studio-alpha.blend'))
if not a.no_render:bpy.ops.render.render(write_still=True)
