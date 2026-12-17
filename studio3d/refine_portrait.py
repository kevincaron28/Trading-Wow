"""Private next-pass studio portrait. Import the posed/cued blend file first."""
import argparse, math, pathlib, sys
import bpy
from mathutils import Vector

p=argparse.ArgumentParser()
p.add_argument('--out',type=pathlib.Path,required=True)
p.add_argument('--preview',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
base=next(o for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
s.frame_set(1)
bpy.context.view_layer.update()
pts=[base.matrix_world@Vector(v) for v in base.bound_box]
top=max(v.z for v in pts);bottom=min(v.z for v in pts);h=top-bottom
x=(min(v.x for v in pts)+max(v.x for v in pts))/2
y=(min(v.y for v in pts)+max(v.y for v in pts))/2
# Do not alter the facial shapes or existing animation in this pass.
for o in list(bpy.data.objects):
    if o.type in {'LIGHT','CAMERA'} or o.name.startswith(('Studio wall','Gold vertical trim')):
        bpy.data.objects.remove(o,do_unlink=True)

def mat(name,rgba,metal=0,rough=.5,emission=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    n=m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Base Color'].default_value=rgba
    n.inputs['Metallic'].default_value=metal
    n.inputs['Roughness'].default_value=rough
    if emission:
        n.inputs['Emission Color'].default_value=rgba
        n.inputs['Emission Strength'].default_value=emission
    return m
def cube(name,loc,dimensions,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.dimensions=dimensions
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(m);return o

# A darker material and sensible radiometric exposure prevents washed-out skin.
skin=base.data.materials[0].node_tree.nodes.get('Principled BSDF')
skin.inputs['Base Color'].default_value=(.055,.19,.034,1)
skin.inputs['Roughness'].default_value=.58
skin.inputs['Subsurface Weight'].default_value=.025
navy=mat('Deep navy backdrop',(.012,.025,.046,1),.1,.52)
panel=mat('Blue inset background',(.018,.045,.072,1),.1,.5,.10)
gold=mat('Muted brushed brass',(.44,.21,.045,1),.65,.35,.025)
black=mat('Desk charcoal',(.012,.021,.027,1),.15,.34)
z=top-h*.10
cube('Studio wall',(x,y+h*.37,z),(h*1.65,.05,h*1.2),navy)
cube('Studio glass panel',(x,y+h*.34,z),(h*.62,.01,h*.52),panel)
for offset in (-.32,.32):
    cube('Gold vertical trim',(x+offset*h,y+h*.325,z),(.008,.008,h*.52),gold)
# Dark desk is foreground, covering the waist and keeping the framing professional.
cube('Desk front',(x,y-h*.26,top-h*.36),(h*.64,.065,h*.15),black)
cube('Desk gold trim',(x,y-h*.30,top-h*.29),(h*.64,.012,.006),gold)

bpy.ops.object.camera_add(location=(x,y-h*.68,z+h*.025))
cam=bpy.context.object;cam.rotation_euler=(Vector((x,y,z))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=64;s.camera=cam

def light(name,offset,power,size,col):
    bpy.ops.object.light_add(type='AREA',location=(x+h*offset[0],y+h*offset[1],z+h*offset[2]))
    o=bpy.context.object;o.name=name;o.rotation_euler=(Vector((x,y,z))-o.location).to_track_quat('-Z','Y').to_euler()
    o.data.energy=power;o.data.size=size*h;o.data.color=col
light('Soft key',(-.33,-.40,.38),38,.44,(1,.89,.72))
light('Soft fill',(.35,-.35,.17),12,.50,(.73,.84,1))
light('Shoulder rim',(.12,.20,.35),32,.31,(.60,.75,1))
s.world.color=(.006,.009,.015)
s.view_settings.view_transform='AgX';s.view_settings.exposure=-.5
s.render.engine='BLENDER_EEVEE_NEXT'
s.render.resolution_x=360;s.render.resolution_y=640;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.render.filepath=str(a.out/'grix-studio-v2.png')
s['status']='Private lighting and framing pass; not approved'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'grix-studio-v2.blend'))
if a.preview:bpy.ops.render.render(write_still=True)
