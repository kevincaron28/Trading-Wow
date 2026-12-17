"""Private camera/light test for real deformable Grix model.
Run as Blender Python after opening grix-real-cues.blend.
"""
import bpy, math, pathlib, argparse, sys
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);p.add_argument('--cpu',action='store_true');p.add_argument('--size',type=int,default=540);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene;base=next(o for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
bpy.context.view_layer.update()
pts=[base.matrix_world@Vector(v) for v in base.bound_box];top=max(v.z for v in pts);bottom=min(v.z for v in pts);height=top-bottom;x=(min(v.x for v in pts)+max(v.x for v in pts))/2;y=(min(v.y for v in pts)+max(v.y for v in pts))/2
print('Mesh bounds',top,bottom,x,y,flush=True)
def mat(name,rgba,metal=0,rough=.4):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=rgba;n.inputs['Metallic'].default_value=metal;n.inputs['Roughness'].default_value=rough;return m
def cube(name,loc,dim,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m);return o
navy=mat('Studio midnight',(.008,.019,.04,1),.3,.3);gold=mat('Brushed gold',(.72,.35,.045,1),.7,.23)
z=top-height*.13
cube('Studio wall',(x,y+height*.6,z),(height*2,.08,height*1.4),navy)
for offset in (-.34,-.31,.31,.34):cube('Gold vertical trim',(x+height*offset,y+height*.57,z),(.006,.005,height),gold)
bpy.ops.object.camera_add(location=(x,y-height*.9,z+height*.035));cam=bpy.context.object;cam.rotation_euler=(Vector((x,y,z))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=52;scene.camera=cam
def light(name,offset,power,size,col):
    loc=(x+height*offset[0],y+height*offset[1],z+height*offset[2])
    bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.rotation_euler=(Vector((x,y,z))-o.location).to_track_quat('-Z','Y').to_euler();o.data.energy=power*height*height;o.data.size=size*height;o.data.color=col
light('Key',(-.35,-.6,.45),140,.6,(1,.87,.67));light('Fill',(.35,-.55,.25),90,.55,(.69,.82,1));light('Rim',(.15,.15,.4),120,.42,(.7,.8,1))
scene.world.color=(.025,.025,.025)
scene.render.engine='CYCLES' if a.cpu else 'BLENDER_EEVEE_NEXT'
if a.cpu:scene.cycles.device='CPU';scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.render.resolution_x=a.size;scene.render.resolution_y=round(a.size*16/9);scene.render.resolution_percentage=100;scene.render.fps=30
scene.frame_set(1);scene.render.image_settings.file_format='PNG';scene.render.filepath=str(a.out/'grix-portrait-private.png')
scene['status']='Private portrait animation test; not approved for public broadcast'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'grix-portrait-rig.blend'))
bpy.ops.render.render(write_still=True)
