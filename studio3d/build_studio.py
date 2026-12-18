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
if episode:bpy.context.scene['goldcandle_episode']=json.dumps(episode)  # the trading floor's screens and tickers read it
if not a.keep_host:bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
else:
    for o in [o for o in bpy.data.objects if o.type in ('CAMERA','LIGHT') or o.get('goldcandle_set_asset') or o.name.startswith(('Studio wall','Gold vertical trim','Anchor desk','Desk gold edge'))]:bpy.data.objects.remove(o,do_unlink=True)
before_set=set(bpy.data.objects)
def mat(name,c,metal=0,rough=.4,emit=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    if emit:p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=emit
    return m
navy=mat('Midnight navy',(.012,.022,.038),.16,.38)
navy2=mat('Dark blue fabric',(.025,.065,.115),0,.65)
gold=mat('Brushed brass',(.70,.39,.10),.58,.36)
floor=mat('Polished slate',(.018,.026,.037),.08,.48)
wall=mat('Studio acoustic panel',(.029,.052,.080),.08,.68)
screen=mat('Screen substrate',(.007,.018,.036),.02,.62)
feature=mat('Embossed satin navy',(.017,.042,.072),.20,.50)
feature_edge=mat('Muted sapphire inlay',(.025,.075,.115),.22,.42)
blue=mat('Backlit cyan',(.035,.23,.34),.05,.48,.45)
lightgold=mat('Gold light strip',(.82,.46,.11),.06,.46,.85)
white=mat('Screen text',(.88,.92,.98),0,.46,.55)
green=mat('Positive tick',(.065,.6,.32),0,.36,.60)
red=mat('Negative tick',(.8,.12,.12),0,.35,.50)
skin=mat('Olive goblin skin',(.115,.28,.047),0,.48)
earinner=mat('Warm ear cartilage',(.25,.15,.058),0,.6)
skinshade=mat('Deep skin',(.065,.14,.028),0,.57)
ivory=mat('Teeth and shirt',(.91,.92,.84),0,.43)
iris=mat('Amber iris',(.95,.49,.07),.15,.3)
black=mat('Pupil and mouth',(.018,.009,.012),0,.4)
hair=mat('Charcoal hair',(.045,.04,.028),0,.58)
# Purpose-built set finishes; matte panels prevent hot reflections behind the presenter.
panel_dark=mat('Dark brushed panel',(.012,.022,.036),.16,.58)
carbon=mat('Counter graphite',(.014,.021,.028),.16,.48)
recess=mat('Panel shadow recess',(.004,.008,.013),0,.66)
for m in (wall,screen,panel_dark,carbon):
    m.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.24
# Slight procedural grain, not a downloaded stock material. Only the rear acoustic panels use it.
n=wall.node_tree.nodes; l=wall.node_tree.links
noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=135;noise.inputs['Detail'].default_value=2
bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.11;bump.inputs['Distance'].default_value=.015
l.new(noise.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs['Normal'],n.get('Principled BSDF').inputs['Normal'])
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
def txt(n,body,loc,size,m,max_width=None):
    cu=bpy.data.curves.new(n,'FONT');cu.body=body;cu.align_x='CENTER';cu.size=size;cu.extrude=.001;cu.space_character=1.055
    for path in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','C:/Windows/Fonts/arialbd.ttf'):
        if Path(path).exists():cu.font=bpy.data.fonts.load(path);break
    ob=bpy.data.objects.new(n,cu);bpy.context.collection.objects.link(ob);ob.location=loc;ob.rotation_euler=(math.pi/2,0,0);use(ob,m)
    # Fit the actual rendered glyph width rather than estimating from character count.
    if max_width:
        bpy.context.view_layer.update()
        if ob.dimensions.x>max_width:ob.scale*=max_width/ob.dimensions.x
    return ob
def line(n,points,m,r=.025):
    cu=bpy.data.curves.new(n,'CURVE');cu.dimensions='3D';cu.bevel_depth=r;cu.bevel_resolution=3
    sp=cu.splines.new('POLY');sp.points.add(len(points)-1)
    for p,v in zip(sp.points,points):p.co=(*v,1)
    ob=bpy.data.objects.new(n,cu);bpy.context.collection.objects.link(ob);return use(ob,m)
def parent(o,p):
    bpy.context.view_layer.update();w=o.matrix_world.copy();o.parent=p;o.matrix_world=w;return o
def pivot(n,loc):
    o=bpy.data.objects.new(n,None);bpy.context.collection.objects.link(o);o.location=loc;return o
# Physical studio built around Claude's unchanged framing / placement contract.
# The counter remains centre z=1.14, height=.17, centre y=-1.02, depth=1.46.
# Sleek navy/brass architecture. No fictional price charts; data only from --episode.
cube('Studio floor',(0,0,-.12),(16,16,.24),floor)
cube('Central wall',(0,3.06,3.90),(12,.32,8),navy,.06)
cube('Rear wall inset',(0,2.87,3.68),(7.95,.18,6.05),recess,.10)
# Deeply recessed matte panels inside the wall. Repeated vertical seams feel architectural.
cube('Market video wall',(0,2.72,2.56),(7.35,.20,2.64),screen,.085)
for side in (-1,1):
    cube('Inlaid brass jamb',(side*3.69,2.55,2.72),(.055,.09,2.92),gold,.012)
    cube('Wall practical',(side*3.53,2.52,2.69),(.027,.055,2.51),blue,.009)
    # Outboard ribbed columns and angle wings leave room for Claude's own cog/lantern dressing.
    panel=cube('Angled side wall',(side*4.55,1.94,2.67),(3.9,.25,5.40),panel_dark,.045)
    panel.rotation_euler.z=side*.33
    for i in range(4):
        xx=side*(2.76+i*.21)
        cube('Vertical architectural strip',(xx,2.75,2.67),(.043,.16,5.25),panel_dark,.012)
    # Gold line only on the edges, rather than a bright grid behind the face.
    cube('Architectural brass edge',(side*3.28,2.62,2.62),(.018,.10,5.12),gold,.004)
# Header panel is deliberately above the head in the vertical wide shot.
cube('Upper dark panel',(0,2.80,6.30),(11.7,.18,2.50),panel_dark,.05)
cube('Upper display frame',(0,2.63,4.61),(7.38,.24,1.05),navy,.08)
cube('Header face inset',(0,2.48,4.61),(6.99,.06,.87),screen,.06)
cube('Gold top trim',(0,2.43,5.10),(7.23,.035,.028),gold,.004)
cube('Header underline',(0,2.42,4.13),(6.9,.02,.019),lightgold,.004)
# Minimal original candle mark, not a price-chart icon. Gold flame and stem.
cube('Network candle stem',(-1.25,2.34,4.67),(.145,.05,.30),gold,.027)
cube('Network candle wick',(-1.25,2.30,4.85),(.025,.035,.06),gold,.005)
mark=ell('Network candle flame',(-1.25,2.28,4.97),(.065,.022,.084),lightgold)
txt('Network wordmark','GOLDCANDLE',(.27,2.34,4.59),.44,white,3.7)
txt('Network subtitle','M A R K E T   N E W S',(.27,2.34,4.30),.165,lightgold,3.7)
# A slim top-of-wall fact band uses verified episode data only. The same facts are repeated in
# Claude's video overlay (safe zones); the set remains sensible when cropped to either close camera.
cube('Facts panel',(0,2.49,3.46),(3.30,.075,.38),panel_dark,.045)
cube('Facts panel accent',(0,2.43,3.64),(3.14,.018,.012),gold,.004)
if episode:
    story=episode['scenes'][0]
    metric=story.get('metric','')
    tone=story.get('tone')
    tone_mat=green if tone=='up' else red if tone=='down' else white
    txt('Market headline',str(metric),(-1.05,2.41,3.40),.21,tone_mat,.90)
    cube('Facts separator',(-.48,2.40,3.46),(.012,.018,.19),gold,.003)
    txt('Market item',str(story.get('title','')),(.55,2.41,3.48),.16,white,1.88)
    txt('Date and market',str(episode['date'])+' / '+str(episode['house']),(0.55,2.41,3.34),.075,white,1.88)
else:
    txt('Placeholder label','PRIVATE STUDIO TEST',(0,2.41,3.48),.18,white,2.95)
    txt('Display disclaimer','NO LIVE DATA',(0,2.41,3.35),.10,lightgold,2.95)
# Physical backdrop texture: a subtle studio signature, not a displayed data series.
# The original beveled candle motif is off-axis and monochrome so it remains secondary
# to the real picture. Its geometry never touches the desk or the imported anchor.
for side in (-1,1):
    xx=side*1.37
    for i in range(3):
        x0=xx+side*.17*i
        line('Subtle relief / wall contour',[(x0,2.602,1.36),(x0+side*.38,2.602,1.73),
             (x0+side*.38,2.602,2.80),(x0+side*.13,2.602,3.06)],feature_edge,.010)
# The raised station emblem is fixed on the outer wing; no fictitious chart or quote.
cube('Secondary candle / stem',(2.78,2.38,1.94),(.13,.055,.36),feature,.018)
cube('Secondary candle / wick',(2.78,2.35,2.15),(.018,.04,.08),gold,.004)
flame=ell('Secondary candle / warm metal',(2.78,2.35,2.27),(.060,.027,.105),gold)
flame.rotation_euler.y=-.20
# Low-key decorative bands deliberately keep the centre beneath the facts panel clear:
# Grix's silhouette contrast in the portrait crops, with no simulated data or extra labels.
for side in (-1,1):
    # Slim, dim side channels sit outside the host's widest facial silhouette.
    # Distinct dark depth, not overlaid fake bars or numerical data.
    cube('Portrait side channel',(side*1.94,2.59,2.60),(.19,.10,1.65),panel_dark,.03)
    cube('Portrait cyan practical',(side*1.94,2.52,2.60),(.018,.021,1.44),blue,.005)
    cube('Portrait brass cap',(side*1.94,2.51,3.42),(.16,.024,.024),gold,.005)
    cube('Lower wall wing',(side*2.8,2.54,1.75),(1.13,.12,.98),panel_dark,.045)
    cube('Wall wing brass strip',(side*2.8,2.45,1.30),(1.05,.018,.018),gold,.004)
# Desk: exact same counter footprint and height for anchored hands and Claude's props.
cube('Desk plinth',(0,-1.03,.12),(3.85,1.31,.21),recess,.10)
cube('Desk pedestal',(0,-.92,.55),(3.7,1.12,1.1),navy,.14)
cube('Desk facade',(0,-1.52,.62),(3.9,.16,.85),panel_dark,.10)
cube('Desk fascia inset',(0,-1.64,.65),(3.48,.08,.58),screen,.07)
cube('Desk light',(0,-1.70,.92),(3.55,.035,.027),lightgold,.007)
cube('Desk counter',(0,-1.02,1.14),(4.12,1.46,.17),carbon,.12)
cube('Desk counter trim',(0,-1.02,1.095),(4.17,1.5,.055),gold,.075)
for side in (-1,1):
    cube('Desk corner inlay',(side*1.73,-1.70,.62),(.035,.022,.47),gold,.009)
    cube('Desk fascia light',(side*1.08,-1.69,.40),(.68,.022,.012),blue,.004)
txt('Desk logo','GOLDCANDLE',(0,-1.72,.70),.205,white,2.52)
txt('Desk subtitle','M A R K E T   D E S K',(0,-1.72,.51),.105,lightgold,2.52)
# Tag the set for clean, repeatable --keep-host rebuilds without touching imported host data.
for o in set(bpy.data.objects)-before_set:o['goldcandle_set_asset']=True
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
light('Key',(-3,-4,6),(0,0,2.5),520,4.4,(1,.91,.78))
light('Fill',(3,-3,4),(0,0,2.5),300,4.5,(.78,.88,1))
light('Rim',(0,2,5),(0,0,2.5),680,3.7,(.58,.78,1))
light('Backdrop',(0,1.82,5.74),(0,2.72,2.8),90,4.4,(.64,.78,1))
# Wall washers are separate from Key/Fill/Rim (which Claude repositions for the real anchor).
# They're between the presenter and backdrop, aimed at the wall rather than the character.
light('Wall wash left',(-2.8,1.72,3.64),(-2.8,2.65,2.38),64,1.5,(.32,.58,1))
light('Wall wash right',(2.8,1.72,3.64),(2.8,2.65,2.38),58,1.6,(.62,.78,1))
light('Low wall gradient',(0,1.70,1.04),(0,2.72,2.25),26,2.6,(.28,.48,.82))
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

