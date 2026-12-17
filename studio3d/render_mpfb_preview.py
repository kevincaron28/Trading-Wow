"""Render a private real-time lip-sync preview and mux its test audio in Blender.
Usage: blender -b grix-studio-v2.blend --python render_mpfb_preview.py --
       --audio speech-test/intro.wav --out preview
No paid services, no network, no publication.
"""
import argparse, pathlib, sys, wave, math
import bpy
p=argparse.ArgumentParser()
p.add_argument('--audio',type=pathlib.Path,required=True)
p.add_argument('--out',type=pathlib.Path,required=True)
p.add_argument('--size',type=int,default=360)
p.add_argument('--step',type=int,choices=[1,2],default=2)
p.add_argument('--encode-only',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
frames=a.out/'frames';frames.mkdir(exist_ok=True)
s=bpy.context.scene
source_fps=30
with wave.open(str(a.audio.resolve()),'rb') as w:
    duration=w.getnframes()/w.getframerate()
fps=source_fps//a.step
count=math.ceil(duration*fps)
width=a.size;height=round(width*16/9)
if not a.encode_only:
    if s.render.fps!=source_fps or not s.get('speech_cue_count'):
        raise RuntimeError('Expected a 30 fps scene with real speech cues')
    if abs(s.frame_end/source_fps-duration)>.12:
        raise RuntimeError('Speech cues and narration duration do not match')
    s.render.resolution_x=width;s.render.resolution_y=height
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'
    for i in range(count):
        path=frames/f'frame-{i+1:05d}.png'
        if path.exists():raise RuntimeError(f'Refuse to overwrite {path}; use unique output')
        s.frame_set(min(s.frame_end,1+i*a.step))
        s.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        print(f'PREVIEW_FRAME {i+1}/{count}',flush=True)
files=sorted(frames.glob('frame-*.png'))
if len(files)!=count:raise RuntimeError(f'Expected {count} frames, found {len(files)}')
edit=bpy.data.scenes.new('Private preview delivery')
if bpy.context.window is not None:bpy.context.window.scene=edit
ed=edit.sequence_editor_create();strips=ed.strips if hasattr(ed,'strips') else ed.sequences
clip=strips.new_image('Rendered 3D frames',str(files[0]),1,1)
for f in files[1:]:clip.elements.append(f.name)
clip.frame_final_duration=count
sound=strips.new_sound('Technical narration',str(a.audio.resolve()),2,1)
edit.frame_start=1;edit.frame_end=count
edit.render.fps=fps;edit.render.resolution_x=width;edit.render.resolution_y=height
edit.render.resolution_percentage=100;edit.render.use_sequencer=True
edit.render.image_settings.file_format='FFMPEG';edit.render.ffmpeg.format='MPEG4'
edit.render.ffmpeg.codec='H264';edit.render.ffmpeg.audio_codec='AAC'
edit.render.ffmpeg.constant_rate_factor='MEDIUM'
edit.render.ffmpeg.audio_bitrate=128
edit.render.filepath=str(a.out/'grix-private-preview.mp4')
edit['status']='PRIVATE technical preview, not approved for posting'
bpy.ops.render.render(animation=True,scene=edit.name)
print('Preview rendered:',edit.render.filepath,'duration',duration,'frames',count,flush=True)
