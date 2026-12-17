"""Grix look-development stills (close-up and medium anchor framing) for the R&D preview branch.
Same navy/gold studio language and three-point light as ChatGPT's portrait_mpfb.py, with the
exposure fixed (AgX, lower light) because ChatGPT's Dec 17 review found the portrait overexposed.
Private R&D only: nothing here is published.
"""
import bpy, pathlib, argparse, sys
from mathutils import Vector
p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);p.add_argument('--size',type=int,default=540);p.add_argument('--samples',type=int,default=24)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);a.out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
base=next(o for o in bpy.data.objects if o.type=='MESH' and o.data.shape_keys and 'viseme_PP' in o.data.shape_keys.key_blocks)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get();ev=base.evaluated_get(dg);me=ev.to_mesh()
zs=[(ev.matrix_world@v.co) for v in me.vertices];top=max(v.z for v in zs);bottom=min(v.z for v in zs);H=top-bottom
x=sum(v.x for v in zs)/len(zs);y=sum(v.y for v in zs)/len(zs);ev.to_mesh_clear()
print('PREVIEW bounds top %.3f bottom %.3f height %.3f'%(top,bottom,H),flush=True)
def mat(name,rgba,metal=0,rough=.4):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=rgba;n.inputs['Metallic'].default_value=metal;n.inputs['Roughness'].default_value=rough;return m
def cube(name,loc,dim,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m);return o
navy=mat('Studio midnight',(.008,.019,.04,1),.3,.3);gold=mat('Brushed gold',(.72,.35,.045,1),.7,.23);wood=mat('Desk walnut',(.05,.025,.012,1),0,.35)
head_z=top-H*.07;chest_z=top-H*.22
cube('Studio wall',(x,y+H*.6,top-H*.2),(H*2,.08,H*1.2),navy)
for off in (-.34,-.31,.31,.34):cube('Gold vertical trim',(x+H*off,y+H*.57,top-H*.2),(.006,.005,H*.8),gold)
cube('Anchor desk',(x,y-H*.16,top-H*.40),(H*.75,H*.22,.05),wood);cube('Desk gold edge',(x,y-H*.27,top-H*.40),(H*.75,.012,.055),gold)
def light(name,off,power,size,col,tz):
    loc=(x+H*off[0],y+H*off[1],tz+H*off[2]);bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name
    o.rotation_euler=(Vector((x,y,tz))-o.location).to_track_quat('-Z','Y').to_euler();o.data.energy=power;o.data.size=size*H;o.data.color=col
light('Key',(-.35,-.6,.30),110,.5,(1,.87,.67),head_z);light('Fill',(.35,-.55,.12),45,.55,(.69,.82,1),head_z);light('Rim',(.15,.35,.25),220,.3,(.7,.8,1),head_z)
scene.world.color=(.01,.012,.018)
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=a.samples;scene.cycles.use_denoising=True
try:scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
except Exception as e:print('view transform',e)
scene.render.resolution_x=a.size;scene.render.resolution_y=round(a.size*16/9);scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam
for shot,(dist,lens,tz,lift) in {'close':(H*.55,60,head_z,0.0),'medium':(H*1.05,45,chest_z,H*.05)}.items():
    cam.location=(x,y-dist,tz+lift);cam.rotation_euler=(Vector((x,y,tz))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens
    scene.render.filepath=str(a.out/f'grix-{shot}.png');bpy.ops.render.render(write_still=True);print('PREVIEW rendered',shot,flush=True)
