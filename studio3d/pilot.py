"""Experimental 3D intro pipeline. Real Rhubarb recognition, no fake market data.
Requires Blender + Rhubarb + FFmpeg; existing validated GoldCandle episode.
Outputs a PRIVATE intro with audio, no external upload or production activation.
"""
import argparse, json, math, os, pathlib, subprocess as sp, sys, hashlib
S=pathlib.Path(__file__).resolve().parent
def run(args):
    print('Running',pathlib.Path(args[0]).name,flush=True);sp.run(list(map(str,args)),check=True)
def probe(p):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(p)]))
def main():
    p=argparse.ArgumentParser();p.add_argument('--episode',required=True,type=pathlib.Path);p.add_argument('--out',required=True,type=pathlib.Path)
    p.add_argument('--blender',default='blender');p.add_argument('--rhubarb',default='rhubarb');p.add_argument('--voice-wav',type=pathlib.Path);p.add_argument('--cpu',action='store_true');p.add_argument('--size',type=int,default=540);p.add_argument('--fps',type=int,default=30);p.add_argument('--speech-only',action='store_true');a=p.parse_args()
    if a.size%2 or a.size<270 or a.fps not in (12,15,24,30):raise ValueError('Invalid size or fps')
    ep=json.loads(a.episode.read_text());assert ep['source'].startswith('https://data.kcaron.top/recap/113/') or ep['source'].startswith('https://data.kcaron.top/latest/113')
    assert ep['house']=='US • PVP HORDE' and ep['scenes'] and ep['scenes'][0]['voice']
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);wav=out/'intro.wav';txt=out/'intro.txt';cue=out/'cues.json';frames=out/'frames'
    text='I’m Grix GoldCandle. '+ep['scenes'][0]['voice'];txt.write_text(text,encoding='utf-8')
    # Locally provided voice recording must match the text. Otherwise fallback to open existing voice pipeline.
    if a.voice_wav:
        run(['ffmpeg','-y','-v','error','-i',a.voice_wav,'-ar','16000','-ac','1',wav]);engine='provided'
    else:
        sys.path.insert(0,str(S.parent/'media'));from render import speak
        tmp=out/'voice.wav';engine=speak(txt,tmp,fallback='rms')
        run(['ffmpeg','-y','-v','error','-i',tmp,'-ar','16000','-ac','1',wav])
    run([a.rhubarb,'-f','json','-o',cue,'--dialogFile',txt,wav])
    d=json.loads(cue.read_text());assert d['mouthCues'] and d['metadata']['duration']>0
    if a.speech_only:return
    flags=['--cpu'] if a.cpu else []
    run([a.blender,'-b','--factory-startup','-t','4','--python',S/'build_studio.py','--','--out',out,'--size',a.size,'--episode',a.episode.resolve(),'--no-render',*flags])
    run([a.blender,'-b',out/'goldcandle-studio-alpha.blend','-t','4','--python',S/'animate_speech.py','--','--cues',cue,'--out',out/'animated.blend','--render','--frames',frames,'--size',a.size,'--fps',a.fps,*flags])
    # Ensure no stale/missing image frames are silently accepted.
    expected=math.ceil(float(d['metadata']['duration'])*a.fps)
    if len(list(frames.glob('frame_*.png')))!=expected:raise RuntimeError('Unexpected frame count; remove stale frames or rerender in a new directory')
    video=out/'private-studio-intro.mp4'
    run(['ffmpeg','-y','-v','error','-framerate',str(a.fps),'-i',frames/'frame_%04d.png','-i',wav,'-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-af','apad','-shortest','-movflags','+faststart',video])
    v=probe(video);vs=next(s for s in v['streams'] if s['codec_type']=='video');assert (vs['width'],vs['height'])==(a.size,round(a.size*16/9));assert any(s['codec_type']=='audio' for s in v['streams'])
    (out/'pilot-metadata.json').write_text(json.dumps({'status':'private_R&D_not_approved','host':'Grix GoldCandle','source':ep['source'],'episode':ep['filename'],'voice_engine':engine,'mouth_cues':len(d['mouthCues']),'fps':a.fps,'sha256':hashlib.sha256(video.read_bytes()).hexdigest()},indent=2))
if __name__=='__main__':main()
