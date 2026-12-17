"""GoldCandle's original goblin market anchor and audio-driven 2D newsroom template.

The mouth rig reacts to the amplitude of the exact generated speech, not an invented
phoneme transcript. All charts use the approved episode numbers only.
"""
from __future__ import annotations
import array, json, math, pathlib, subprocess as sp, sys
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ASSETS=pathlib.Path(__file__).resolve().parent/'assets'
FPS=15
HOST_NAME="Grix GoldCandle"
TEMPLATE="newsroom-goblin-v1"
SHOT=(68,176,914,740)
CARD=(68,768,914,1352)

def audio_levels(wav, seconds, fps=FPS):
    raw=sp.check_output(['ffmpeg','-v','error','-i',str(wav),'-f','s16le','-ac','1','-ar','12000','-'])
    data=array.array('h',raw)
    if sys.byteorder!='little':data.byteswap()
    chunk=12000//fps
    rms=[math.sqrt(sum(v*v for v in data[i:i+chunk])/max(1,len(data[i:i+chunk]))) for i in range(0,len(data),chunk)]
    nonzero=sorted(x for x in rms if x>100)
    scale=nonzero[max(0,round(len(nonzero)*.90)-1)] if nonzero else 1
    result=[]
    for i in range(math.ceil(seconds*fps)):
        level=rms[i] if i<len(rms) else 0
        result.append(0 if level<max(120,scale*.085) else min(3,max(1,round(3*math.sqrt(level/max(scale,1))))))
    return result

def caption_groups(text, length):
    words=text.split()
    groups=[' '.join(words[i:i+5]) for i in range(0,len(words),5)] or ['']
    if len(groups)>1 and len(groups[-1].split())==1:groups[-2]+=' '+groups.pop()
    weights=[max(1,len(t.replace(' ',''))) for t in groups]
    total=sum(weights);at=0;result=[]
    for t,w in zip(groups,weights):
        end=at+length*w/total
        result.append((at,end,t));at=end
    return result

def caption_at(groups,t):
    return next((line for start,end,line in groups if start<=t<end),'')

class Presenter:
    """A single original portrait, calibrated mouth region and subtle camera movement."""
    def __init__(self,folder=ASSETS):
        cfg=json.loads((folder/'goblin-rig.json').read_text())
        original=Image.open(folder/'goblin-anchor.jpg').convert('RGB')
        if list(original.size)!=cfg['size']:raise ValueError("Goblin rig dimensions do not match portrait")
        x,y,w,h=cfg['mouth']
        if not (0<x<x+w<original.width and 0<y<y+h<original.height):raise ValueError("Invalid goblin mouth region")
        self.name=cfg.get('name',HOST_NAME)
        self.original=original
        self.poses=[original]
        speaking=Image.open(folder/'goblin-speaking.jpg').convert('RGB')
        if speaking.size!=original.size:raise ValueError("Speaking pose dimensions do not match portrait")
        patch=speaking.crop((x,y,x+w,y+h))
        for level in (1,2,3):
            # The independently generated speaking pose is cropped to the calibrated
            # mouth region. Compress the open vowel for intermediate amplitudes.
            # Soft blending keeps all other original face features unchanged.
            im=original.copy(); ph=round(h*(.66,.83,1.0)[level-1])
            pose=patch.resize((w,ph),Image.Resampling.LANCZOS)
            mask=Image.new('L',(w,ph));m=ImageDraw.Draw(mask)
            m.rounded_rectangle((8,4,w-9,ph-5),radius=18,fill=255)
            mask=mask.filter(ImageFilter.GaussianBlur(10))
            im.paste(pose,(x,y),mask)
            self.poses.append(im)
        self.frames=[ImageOps.fit(p,(SHOT[2]-SHOT[0]+24,SHOT[3]-SHOT[1]+24),method=Image.Resampling.LANCZOS,centering=(.5,.40)) for p in self.poses]
    def frame(self,level,t):
        image=self.frames[max(0,min(3,int(level)))]
        dx=12+round(4*math.sin(t*1.15));dy=12+round(2*math.sin(t*1.75))
        return image.crop((dx,dy,dx+SHOT[2]-SHOT[0],dy+SHOT[3]-SHOT[1]))

def _fit(d,text,x,y,size,maxw,color,bold=True):
    from render import label
    return label(d,x,y,str(text),size,color,bold,maxw=maxw)

def _page(ep,s,n,total,reveal,cta=False):
    from render import logo, font, GOLD,WHITE,MUTED,GREEN,RED
    im=Image.new('RGB',(1080,1920),'#0B1421');d=ImageDraw.Draw(im)
    for y in range(0,1920,12):
        k=y/1920;d.rectangle((0,y,1080,y+11),fill=(11+int(k*7),20+int(k*10),33+int(k*14)))
    d.rectangle((0,0,1080,12),fill=GOLD)
    logo(d,68,72)
    _fit(d,'GOLDCANDLE',136,75,42,600,GOLD)
    _fit(d,'MARKET NEWS',136,127,25,400,WHITE)
    kind=ep['kind'];tag={'daily':'DAILY REPORT','weekly':'WEEKLY REPORT','alert':'PRICE ALERT','raid':'RAID WATCH'}[kind]
    tagcol=RED if kind=='alert' else GOLD
    d.rounded_rectangle((646,81,914,140),radius=9,fill=tagcol)
    _fit(d,tag,660,94,27,242,'#111A26')
    # Headline card with hierarchy and source time. No fabricated "live" indicator.
    d.rounded_rectangle(CARD,radius=18,fill='#18283A',outline='#33485C',width=2)
    if cta:
        _fit(d,'YOUR AUCTION HOUSE EDGE',95,796,26,790,GOLD)
        _fit(d,'Track prices. Spot trends.',95,850,49,790,WHITE)
        _fit(d,'GoldCandle for Android',95,914,40,790,WHITE)
        shot=None
        if ep.get('capture'):
            try:
                shot=Image.open(ep['capture']).convert('RGB')
                shot=shot.crop((0,0,shot.width,min(shot.height,int(shot.width*.43))))
                shot.thumbnail((755,190)); im.paste(shot,(95,976))
                _fit(d,'Actual GoldCandle recap view',95,1166,22,755,MUTED,False)
                d=ImageDraw.Draw(im)
            except (OSError,ValueError):shot=None
        if shot is None:
            for i,t in enumerate(('Market recaps & price history','Watchlists & price alerts')):
                d.ellipse((98,1012+i*65,114,1028+i*65),fill=GREEN);_fit(d,t,136,996+i*65,33,740,WHITE,False)
        d.rounded_rectangle((95,1237,887,1320),radius=12,fill=GOLD)
        _fit(d,'GET IT ON GOOGLE PLAY',127,1256,42,730,'#101721')
    else:
        col={'up':GREEN,'down':RED,'gold':GOLD}[s['tone']]
        d.rectangle((68,788,78,856),fill=col)
        _fit(d,s['label'],96,796,30,790,col)
        title=s['title'];_fit(d,title,96,846,55,790,WHITE)
        _fit(d,s['metric'],96,916,116,790,col)
        spark=s.get('spark') or []
        valid=[v for v in spark if isinstance(v,(int,float)) and math.isfinite(v) and v>0]
        if len(valid)>=4 and max(valid)>min(valid):
            lo,hi=min(valid),max(valid)
            left,top,right,bottom=100,1090,880,1210
            for yy in (top,(top+bottom)//2,bottom):d.line((left,yy,right,yy),fill='#395367',width=2)
            prev=None
            for i,v in enumerate(spark):
                if i>math.floor(reveal*(len(spark)-1)):break
                if not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0:prev=None;continue
                pt=(left+(right-left)*i/(len(spark)-1),bottom-(v-lo)/(hi-lo)*(bottom-top))
                if prev:d.line((prev,pt),fill=col,width=5)
                prev=pt
            if prev:d.ellipse((prev[0]-5,prev[1]-5,prev[0]+5,prev[1]+5),fill=col)
            # Item prices are copper, unlike market-index chart values.
            _fit(d,f'PRICE RANGE: {lo/10000:.2f}g – {hi/10000:.2f}g',100,1058,21,790,MUTED)
            if 'before' in s:_fit(d,s['before_label']+'  →  '+s['after_label'],100,1224,34,790,WHITE)
        elif 'before' in s:
            vals=[s['before'],s['after']];m=max(vals)*1.05
            for i,v in enumerate(vals):
                y=1060+i*85
                _fit(d,[s.get('before_key','PREVIOUS'),s.get('after_key','CURRENT')][i],100,y,22,550,MUTED)
                _fit(d,[s['before_label'],s['after_label']][i],584,y,26,300,WHITE)
                d.rounded_rectangle((100,y+38,880,y+64),radius=10,fill='#31465A')
                width=780*v/m*(1 if i==0 else reveal)
                if width>4:d.rounded_rectangle((100,y+38,100+width,y+64),radius=10,fill=col if i else '#8296AA')
        else:
            d.line((100,1105,880,1105),fill='#42586F',width=2)
            _fit(d,s['note'],100,1150,38,780,WHITE,False)
        if 'before' in s or (len(valid)>=4 and max(valid)>min(valid)):
            _fit(d,s['note'],100,1294,26,790,MUTED,False)
    # Subtitle zone stays above platform controls and away from the right rail.
    d.rounded_rectangle((68,1374,914,1515),radius=14,fill='#111C2A',outline='#354A63',width=2)
    _fit(d,ep['house']+'  •  '+ep['date'],68,1558,26,846,WHITE)
    _fit(d,ep['period']+'  •  Synthetic presenter & voice',68,1600,22,846,MUTED,False)
    _fit(d,'GoldCandle auction data • estimates',68,1640,22,846,MUTED,False)
    for i in range(total):
        x=68+i*(846//total);d.rounded_rectangle((x,1530,x+846//total-9,1538),radius=3,fill=GOLD if i<=n else '#354B61')
    return im

def composite(base,host,level,t,subtitle,ep):
    from render import GOLD,WHITE,MUTED
    im=base.copy();im.paste(host.frame(level,t),(SHOT[0],SHOT[1]));d=ImageDraw.Draw(im)
    d.rectangle(SHOT,outline='#3B536A',width=2)
    # Broadcast lower third is intentionally separate from market card.
    d.rectangle((68,650,914,740),fill='#101B29')
    d.rectangle((68,650,76,740),fill=GOLD)
    _fit(d,host.name.upper(),93,663,32,530,WHITE)
    _fit(d,'MARKET DESK',93,706,20,480,GOLD)
    _fit(d,'AI HOST',735,700,21,150,MUTED)
    if subtitle:
        # group text limited to 5/6 words; split max two lines at safe width.
        from render import font
        lines=[];cur=''
        for w in subtitle.split():
            n=(cur+' '+w).strip()
            if cur and d.textlength(n,font=font(41))>788:lines.append(cur);cur=w
            else:cur=n
        if cur:lines.append(cur)
        for i,line in enumerate(lines[:2]):_fit(d,line,95,1402+i*48,41,790,WHITE)
    return im

def render_clip(ep,s,n,total,wav,path,seconds,host,cta=False):
    """Stream original frames to FFmpeg; no external avatar service or AI API key."""
    levels=audio_levels(wav,seconds)
    from render import duration
    groups=caption_groups(s['voice'],duration(wav)+.1)
    bases=[_page(ep,s,n,total,max(.08,(f+1)/9),cta) for f in range(9)]
    args=['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1080x1920','-framerate',str(FPS),'-i','-','-i',str(wav),
          '-vf','fps=30,format=yuv420p','-af','aresample=48000,apad','-ac','2','-t',str(seconds),
          '-c:v','libx264','-preset','veryfast','-crf','20','-threads','2','-c:a','aac','-b:a','128k','-movflags','+faststart',str(path)]
    proc=sp.Popen(args,stdin=sp.PIPE)
    try:
        for i,level in enumerate(levels):
            t=i/FPS
            im=composite(bases[min(8,i)],host,level,t,caption_at(groups,t),ep)
            proc.stdin.write(im.tobytes())
    finally:
        proc.stdin.close()
        rc=proc.wait()
    if rc:raise sp.CalledProcessError(rc,args)
    return groups
