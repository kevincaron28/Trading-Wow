import json, pathlib, subprocess as sp, tempfile, sys, math, os, shutil, wave
from PIL import Image, ImageDraw, ImageFont
P=pathlib.Path(__file__).resolve().parent
W,H=1080,1920
GOLD='#F1C45D'; WHITE='#F6F8FC'; MUTED='#A5B4C7'; GREEN='#46E2A3'; RED='#FF797D'; BG='#101721'; PANEL='#192535'
FONTS=pathlib.Path('/usr/share/fonts/truetype/artifacts/inter')
def font(size,bold=True):
    f=FONTS/('Inter_700Bold.ttf' if bold else 'Inter_400Regular.ttf')
    if not f.exists():
        candidates=list(pathlib.Path('/usr/share/fonts').rglob('Inter-Bold.otf' if bold else 'Inter-Regular.otf'))
        f=candidates[0] if candidates else pathlib.Path('/usr/share/fonts/truetype/dejavu')/('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')
    return ImageFont.truetype(str(f),size)
def label(d,x,y,t,size=38,color=WHITE,bold=True,maxw=820):
    while d.textlength(t,font=font(size,bold))>maxw and size>16: size-=1
    d.text((x,y),t,font=font(size,bold),fill=color)
    return size
def logo(d,x,y):
    d.rounded_rectangle((x,y+18,x+28,y+67),radius=4,fill=GOLD)
    d.polygon([(x+14,y),(x+25,y+17),(x+14,y+27),(x+4,y+17)],fill=GOLD)
    d.line((x+40,y+29,x+40,y+66),fill=GREEN,width=4);d.rectangle((x+33,y+38,x+47,y+56),fill=GREEN)
def base(ep,n,total):
    im=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(im)
    for y in range(0,H,8):
        k=y/H;d.rectangle((0,y,W,y+7),fill=(16+int(5*k),23+int(9*k),33+int(16*k)))
    for x in range(56,W,100): d.line((x,260,x,1518),fill='#1A2939',width=1)
    for y in range(280,1518,100): d.line((56,y,1020,y),fill='#1A2939',width=1)
    d.rectangle((0,0,W,12),fill=GOLD)
    logo(d,68,98); label(d,136,101,'GOLDCANDLE',49,GOLD)
    label(d,136,166,'WOW FOREVER MARKET NEWS',26,MUTED)
    d.line((68,225,914,225),fill='#425169',width=2)
    label(d,68,260,ep['type'],34,GOLD);label(d,68,311,ep['house'],31,WHITE)
    label(d,68,355,ep['date']+'  |  '+ep['period'],27,MUTED,maxw=850)
    label(d,68,1610,'GOLDCANDLE AUCTION DATA • AI VOICE',24,MUTED)
    label(d,68,1646,'Estimates • verify prices in game',24,MUTED,False)
    for i in range(total):
        x=68+i*(846//total); d.rounded_rectangle((x,1572,x+846//total-10,1581),radius=4,fill=GOLD if i<=n else '#344356')
    return im,d
def scene(ep,s,n,total,reveal=1.0):
    im,d=base(ep,n,total); col={'up':GREEN,'down':RED,'gold':GOLD}[s['tone']]
    d.rounded_rectangle((68,435,914,1369),radius=28,fill=PANEL,outline='#33455A',width=2)
    d.rounded_rectangle((92,461,104,531),radius=5,fill=col)
    label(d,125,472,s['label'],34,col)
    # title wraps naturally across two lines if needed
    words=s['title'].split(); lines=[]; cur=''
    for word in words:
        test=(cur+' '+word).strip()
        if d.textlength(test,font=font(60))>775 and cur: lines.append(cur);cur=word
        else:cur=test
    if cur:lines.append(cur)
    for i,line in enumerate(lines):label(d,101,568+i*74,line,60,WHITE,maxw=775)
    label(d,101,751,s['metric'],148,col,maxw=780)
    spark=s.get('spark') or []
    values=[x for x in spark if isinstance(x,(int,float)) and math.isfinite(x) and x>0]
    if len(values)>=4 and max(values)>min(values):
        left,top,right,bottom=106,980,870,1175
        lo,hi=min(values),max(values)
        for yy in (top,(top+bottom)//2,bottom):d.line((left,yy,right,yy),fill='#314758',width=2)
        prev=None
        for i,v in enumerate(spark):
            if i>math.floor(reveal*(len(spark)-1)):break
            if not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0:prev=None;continue
            pt=(left+(right-left)*i/(len(spark)-1),bottom-(v-lo)/(hi-lo)*(bottom-top))
            if prev is not None:d.line([prev,pt],fill=col,width=7)
            prev=pt
        if prev:d.ellipse((prev[0]-8,prev[1]-8,prev[0]+8,prev[1]+8),fill=col)
        label(d,left,935,f"PERIOD PRICE RANGE: {lo/10000:.2f}g – {hi/10000:.2f}g",28,MUTED)
        if 'before' in s:
            label(d,left,1195,s.get('before_label','')+'  →  '+s.get('after_label',''),43,WHITE)
    elif 'before' in s:
        vals=[s['before'],s['after']];m=max(vals)*1.05
        for i,(v,txt) in enumerate(zip(vals,[s['before_label'],s['after_label']])):
            y=960+i*132
            desc=[s.get('before_key','BEFORE'),s.get('after_key','AFTER')][i]
            label(d,102,y,desc,27,MUTED)
            label(d,595,y,txt,32,WHITE,maxw=275)
            d.rounded_rectangle((102,y+52,875,y+83),radius=14,fill='#29394B')
            width=773*v/m*(reveal if i else 1)
            if width>=4:d.rounded_rectangle((102,y+52,102+width,y+83),radius=14,fill=col if i else '#687F98')
    else:
        d.line((102,1005,875,1005),fill='#40526B',width=3)
        label(d,102,1042,s['note'],42,WHITE,maxw=773)
    if 'before' in s or values:label(d,102,1280,s['note'],31,MUTED,maxw=773)
    return im
def cta(ep,n,total):
    im,d=base(ep,n,total)
    d.rounded_rectangle((68,435,914,1369),radius=28,fill=PANEL,outline=GOLD,width=3)
    logo(d,104,501)
    label(d,104,615,'Know the market.',82,WHITE,maxw=780)
    label(d,104,722,'Before you trade.',78,GOLD,maxw=780)
    capture=ep.get('capture')
    if capture:
        try:
            shot=Image.open(capture).convert('RGB')
            # Real app capture, cropped only to the visible overview heading/top panel.
            shot=shot.crop((0,0,shot.width,min(shot.height,int(shot.width*.43))))
            shot.thumbnail((765,270)); im.paste(shot,(104,872))
            label(d,105,1143,'Actual GoldCandle recap view',22,MUTED)
        except (OSError,ValueError):capture=None
    if not capture:
        for i,t in enumerate(['24H & 7D market recaps','Price charts and watchlists','Custom price and deal alerts']):
            y=890+i*82;d.ellipse((108,y+12,130,y+34),fill=GREEN);label(d,155,y,t,39,WHITE,maxw=710)
    d.rounded_rectangle((104,1177,875,1290),radius=20,fill=GOLD)
    label(d,145,1207,'GET GOLDCANDLE ON GOOGLE PLAY',42,'#101721',maxw=690)
    label(d,105,1312,'Free on Android  •  Search GoldCandle',28,MUTED)
    return im
def run(args):sp.run(['ffmpeg','-v','error','-y',*args],check=True)
def duration(p):return float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',str(p)]))
def stamp(v):
    ms=round(v*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000);return f'{h:02}:{m:02}:{s:02},{ms:03}'
def caption(im,voice):
    d=ImageDraw.Draw(im);words=voice.split();lines=[];line=''
    for word in words:
        t=(line+' '+word).strip()
        if d.textlength(t,font=font(32))>800 and line:lines.append(line);line=word
        else:line=t
    if line:lines.append(line)
    size=32 if len(lines)<=3 else 28
    d.rounded_rectangle((68,1388,914,1556),radius=16,fill='#101721',outline='#34465C',width=2)
    for i,l in enumerate(lines[:4]):label(d,88,1404+i*35,l,size,WHITE,maxw=800)

def speak(txt,wav, fallback='slt', anchor=None, lang="en"):
    """Narrate one scene. With an anchor, that anchor's goblin voice (media/voices.py: Kokoro, else Piper, plus
    pitch and tone effects that keep the timing); without one, the original Piper voice; flite as the last resort.
    lang "fr" (the French weekly): a French voice or an error, never an English voice reading French."""
    if anchor or os.environ.get("KOKORO_MODEL") or lang=="fr":
        import voices
        engine=voices.say(txt,wav,anchor or "grix",lang=lang)
        if engine:return engine
        if lang=="fr":raise RuntimeError("no French voice (Kokoro) available; the French show is not made with an English voice")
    voice=os.environ.get("PIPER_VOICE")
    if voice and not anchor:
        try:
            # piper_tts is the current package; older installations use piper.
            import importlib.util
            mod="piper_tts" if importlib.util.find_spec("piper_tts") else "piper"
            # Slightly brisker than default (research: ~160-175 wpm suits Shorts); text from file, not argv.
            sp.run([sys.executable,"-m",mod,"-m",voice,"-f",str(wav),"-i",str(txt),"--length-scale",os.environ.get("PIPER_LENGTH_SCALE","0.92"),"--sentence-silence","0.15"],check=True,timeout=90)
            return "piper"
        except (OSError,sp.SubprocessError,ValueError):
            print("Neural voice unavailable; using offline fallback",flush=True)
    run(['-f','lavfi','-i',f'flite=textfile={txt}:voice={fallback}','-ar','48000','-ac','2',str(wav)])
    return "flite"
def closing_line(ep):
    """The anchor's sign-off (produce.py sets ep['cta']); older episode files keep the original line."""
    return ep.get("cta") or "Free on Google Play. Search GoldCandle."

def validate_video(out):
    raw=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(out)]))
    v=next(s for s in raw['streams'] if s['codec_type']=='video')
    a=next(s for s in raw['streams'] if s['codec_type']=='audio')
    if (v['width'],v['height'],v['codec_name'],a['codec_name'])!=(1080,1920,'h264','aac') or not 10<=float(raw['format']['duration'])<=59:
        raise ValueError("Export failed Shorts format check")
    return raw

def render_classic(ep,out):
    out=pathlib.Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    scenes=ep['scenes']+[{'voice':closing_line(ep)}]
    subs=[];elapsed=0
    with tempfile.TemporaryDirectory() as td:
        td=pathlib.Path(td);clips=[]
        for i,s in enumerate(scenes):
            pic=td/f'{i}.png'; wav=td/f'{i}.wav'; clip=td/f'{i}.mp4'; txt=td/f'{i}.txt'
            txt.write_text(s['voice'])
            engine=speak(txt,wav,anchor=ep.get('anchor'))
            seconds=max(4,math.ceil((duration(wav)+.65)*30)/30)
            # Reveal source charts over the first 0.5 seconds; no synthetic price movement.
            for f in range(15):
                im=scene(ep,s,i,len(scenes),max(.08,(f+1)/15)) if i<len(scenes)-1 else cta(ep,i,len(scenes))
                caption(im,s['voice']);im.save(td/f'{i}-{f:02}.png')
            vf=f"tpad=stop_mode=clone:stop_duration={seconds},fade=t=in:st=0:d=0.10,format=yuv420p"
            run(['-framerate','30','-i',str(td/f'{i}-%02d.png'),'-i',str(wav),'-vf',vf,'-af','aresample=48000,apad','-ac','2','-t',str(seconds),'-c:v','libx264','-preset','veryfast','-crf','20','-threads','2','-c:a','aac','-b:a','128k','-movflags','+faststart',str(clip)])
            clips.append(clip);subs.append(f'{i+1}\n{stamp(elapsed)} --> {stamp(elapsed+min(seconds-.15,duration(wav)+.15))}\n{s["voice"]}\n');elapsed+=seconds
        manifest=td/'list.txt';manifest.write_text(''.join(f"file '{c}'\n" for c in clips))
        run(['-f','concat','-safe','0','-i',str(manifest),'-c','copy','-movflags','+faststart',str(out)])
        out.with_suffix('.srt').write_text('\n'.join(subs))
    validate_video(out)
    print(out,round(duration(out),2),'seconds',flush=True)
    return {"template":"classic","voice_engine":engine,"synthetic_presenter":False}

TEMPLATES=("broadcast-v2","broadcast-v2-anchor","classic","newsroom-goblin-v1")
def template():
    """GOLDCANDLE_TEMPLATE picks the look. Default broadcast-v2 (presenter-free motion broadcast);
    classic = the first chart format (rollback); the two anchor looks are opt-in until Kevin approves one."""
    t=os.environ.get("GOLDCANDLE_TEMPLATE") or "broadcast-v2"
    if t not in TEMPLATES:raise ValueError(f"unknown GOLDCANDLE_TEMPLATE {t!r}")
    return t
def uses_presenter():return template() in ("broadcast-v2-anchor","newsroom-goblin-v1")
def render(ep,out):
    t=template()
    if t=="classic":return render_classic(ep,out)
    if t.startswith("broadcast-v2"):
        from broadcast_v2 import render_v2
        out=pathlib.Path(out)
        info=render_v2(ep,out,lambda txt,wav:speak(txt,wav,fallback='slt',anchor=ep.get('anchor')),presenter=t=="broadcast-v2-anchor")
        subs=info.pop("subtitles")
        out.with_suffix('.srt').write_text('\n'.join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{line}\n" for i,(a,b,line) in enumerate(subs,1)),encoding="utf-8")
        validate_video(out)
        print(out,round(duration(out),2),'seconds',flush=True)
        return info
    from broadcast import Presenter, render_clip, TEMPLATE
    out=pathlib.Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    host=Presenter()
    scenes=ep['scenes']+[{'voice':closing_line(ep)}]
    elapsed=0.;subentries=[];engines=set()
    with tempfile.TemporaryDirectory() as td:
        td=pathlib.Path(td);clips=[]
        for i,s in enumerate(scenes):
            wav=td/f'{i}.wav';clip=td/f'{i}.mp4';txt=td/f'{i}.txt'
            txt.write_text(s['voice'])
            engines.add(speak(txt,wav,fallback='rms',anchor=ep.get('anchor')))
            seconds=max(4,math.ceil((duration(wav)+.65)*30)/30)
            groups=render_clip(ep,s,i,len(scenes),wav,clip,seconds,host,cta=i==len(scenes)-1)
            actual=duration(clip)
            for start,end,line in groups:
                if line:subentries.append((elapsed+start,elapsed+min(end,actual-.02),line))
            elapsed+=actual;clips.append(clip)
        manifest=td/'list.txt';manifest.write_text(''.join(f"file '{c}'\n" for c in clips))
        run(['-f','concat','-safe','0','-i',str(manifest),'-c','copy','-movflags','+faststart',str(out)])
    out.with_suffix('.srt').write_text('\n'.join(f"{i}\n{stamp(start)} --> {stamp(end)}\n{line}\n" for i,(start,end,line) in enumerate(subentries,1)),encoding="utf-8")
    validate_video(out)
    print(out,round(duration(out),2),'seconds',flush=True)
    return {"template":TEMPLATE,"presenter":host.name,"voice_engine":",".join(sorted(engines)),"synthetic_presenter":True,"animation":"audio-driven approximate mouth motion"}

if __name__=='__main__':
    episodes=json.loads(pathlib.Path(sys.argv[1] if len(sys.argv)>1 else P/'episodes.json').read_text())
    if isinstance(episodes,dict):episodes=[episodes]
    names=['goldcandle-daily-2026-12-16','goldcandle-weekly-2026-12-14','goldcandle-price-watch-2026-12-16']
    for i,e in enumerate(episodes):
        name=e.get('filename') or (names[i] if len(episodes)==3 else 'goldcandle-'+e['type'].lower().replace(' ','-'))
        render(e,P/'output'/f'{name}.mp4')
