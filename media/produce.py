"""Generate English GoldCandle video episodes from its public, versioned JSON feed."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, math, pathlib, time, urllib.request
from zoneinfo import ZoneInfo
from render import render

BASE = "https://data.kcaron.top/"
PLAY = "https://play.google.com/store/apps/details?id=top.kcaron.goldline"
RECAP = "https://kcaron.top/goldcandle/recaps/"
HOUSE = 113
UTC = dt.timezone.utc
ET = ZoneInfo("America/Toronto")

def fetch(path):
    for i in range(3):
        try:
            req = urllib.request.Request(BASE + path + "?t=" + str(int(time.time())//60), headers={"User-Agent":"GoldCandleMedia/1.0", "Accept":"application/json"})
            with urllib.request.urlopen(req, timeout=35) as res:
                data=res.read(24*1024*1024+1)
                if len(data)>24*1024*1024: raise ValueError("data file too large")
                return json.loads(data)
        except (OSError, ValueError):
            if i==2: raise
            time.sleep(2**i)

def number(x): return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x)
def positive(x): return number(x) and x>0
def pct(x,signed=True):
    if not number(x): raise ValueError("nonfinite percent")
    n=f"{abs(x):.0f}" if abs(x)>=10 else f"{abs(x):.1f}"
    return ("+" if x>0 and signed else "−" if x<0 and signed else "")+n+"%"
def speech_pct(x): return pct(x,False).replace("%"," percent")
def gold(copper):
    if not positive(copper): raise ValueError("invalid price")
    c=round(copper); g,r=divmod(c,10000);s,c=divmod(r,100)
    return " ".join(v for v in (f"{g:,}g" if g else "",f"{s}s" if s else "",f"{c}c" if c else "") if v)
def speech_gold(copper):
    c=round(copper);g,r=divmod(c,10000);s,c=divmod(r,100)
    return ", ".join(v for v in (f"{g} gold" if g else "",f"{s} silver" if s else "",f"{c} copper" if c else "") if v)
def name(catalog,item):
    row=catalog.get(str(item))
    return row[0].strip() if isinstance(row,list) and row and isinstance(row[0],str) and row[0].strip() else None
def key_for(kind, now):
    day=now.date()
    if kind=="alert": return day.isoformat()
    if now.hour<13 or (now.hour==13 and now.minute<30): day-=dt.timedelta(days=1)
    if kind=="weekly": day-=dt.timedelta(days=day.weekday())
    return day.isoformat()
def check_recap(r,kind,key,now,manual=False):
    end=dt.datetime.fromisoformat(key).replace(hour=13,tzinfo=UTC).timestamp()
    if (r.get("v"),r.get("house"),r.get("kind"),r.get("key"))!=(1,HOUSE,kind,key):
        raise ValueError("recap identity mismatch")
    if r.get("end")!=end or r.get("start")!=end-(7 if kind=="weekly" else 1)*86400:
        raise ValueError("recap period mismatch")
    if end>now.timestamp() or (not manual and now.timestamp()-end> (30*3600 if kind=="daily" else 30*3600)):
        raise ValueError("future or stale recap")
def tone(c):return "up" if c>0 else "down" if c<0 else "gold"
def direction(c):return "rose" if c>0 else "fell" if c<0 else "was unchanged"
def compare(label,title,before,after,change,voice,price=False,spark=None,note="End of period comparison"):
    return dict(label=label,title=title,metric=pct(change),tone=tone(change),before=before,after=after,
                before_label=gold(before) if price else f"{before:.2f}",after_label=gold(after) if price else f"{after:.2f}",
                voice=voice,note=note,spark=spark)
def consistent(before,after,change):
    return positive(before) and positive(after) and number(change) and abs((after/before-1)*100-change)<0.2
def valid_movers(rows,catalog,sign):
    return sorted([x for x in rows or [] if isinstance(x,list) and len(x)>=5 and name(catalog,x[0]) and
                   consistent(x[1],x[2],x[3]) and x[3]*sign>0 and positive(x[4]) and x[4]>=10 and min(x[1:3])>=10000 and x[4]*x[2]>=5_000_000],key=lambda x:-abs(x[3]))
def format_date(ts):return dt.datetime.fromtimestamp(ts,UTC).strftime("%b %d, %Y").upper()
def base_episode(kind,key,end):
    when=format_date(end)
    return {"type":{"daily":"DAILY MARKET","weekly":"WEEKLY MARKET","alert":"PRICE WATCH","raid":"RAID MARKET"}[kind],
      "date":when,"period":("7D • ENDS 13:00 UTC" if kind=="weekly" else "24H • ENDS 13:00 UTC") if kind!="alert" else dt.datetime.fromtimestamp(end,UTC).strftime("SNAPSHOT %H:%M UTC"),
      "house":"US • PVP HORDE","filename":f"goldcandle-113-{kind}-{key}","kind":kind,"key":key,"snapshot":end,
      "source":BASE+(f"latest/{HOUSE}.json" if kind=="alert" else f"recap/{HOUSE}/{'daily' if kind=='raid' else kind}-{key}.json"),
      "scenes":[]}
def recap_episode(r,catalog,kind,key,now,manual=False):
    check_recap(r,"weekly" if kind=="weekly" else "daily",key,now,manual)
    ep=base_episode(kind,key,r["end"])
    win="the week" if kind=="weekly" else "the day"
    market=next((x for x in r.get("indexes") or [] if len(x)>=4 and x[0]=="gl100" and consistent(x[1],x[2],x[3])),None)
    risers=valid_movers(r.get("risers"),catalog,1); fallers=valid_movers(r.get("fallers"),catalog,-1)
    def mover(row,tag):
        item,b,a,c,sold=row[:5]; title=name(catalog,item)
        return compare(tag,title,b,a,c,f"{title} {direction(c)} {speech_pct(c)} to {speech_gold(a)}.",price=True,spark=(r.get("sparks") or {}).get(str(item)),note=f"Estimated sales/day: {sold:,.0f}")
    if kind=="raid":
        raid=r.get("raid") or {}; change=raid.get("change")
        if r.get("salesKnown") is False or not number(change):return None
        ep["scenes"].append(dict(label="RAID CONSUMABLES",title="Estimated sales",metric=pct(change),tone=tone(change),note="Versus the previous daily period",voice=f"Estimated raid consumable sales {direction(change)} {speech_pct(change)} versus the previous day."))
        rows=[x for x in raid.get("rows",[]) if len(x)>=4 and name(catalog,x[0]) and positive(x[2]) and number(x[3])]
        for item,sold,price,c in sorted(rows,key=lambda x:-abs(x[3]))[:2]:
            ep["scenes"].append(dict(label="CONSUMABLE WATCH",title=name(catalog,item),metric=gold(price),tone=tone(c),note=f"{pct(c)} market price change",spark=(r.get("sparks") or {}).get(str(item)),voice=f"{name(catalog,item)} was {speech_gold(price)}, {abs(c):.1f} percent {'higher' if c>=0 else 'lower'}."))
    else:
        if not market or not (risers or fallers):return None
        index=compare("MARKET INDEX","GoldCandle 100",*market[1:4],f"The GoldCandle one hundred index {direction(market[3])} {speech_pct(market[3])} over {win}.",note="100 most-traded items")
        if kind=="weekly":ep["scenes"].append(index)
        if risers:ep["scenes"].append(mover(risers[0],"TOP GAINER"))
        if kind=="daily":ep["scenes"].append(index)
        if fallers:ep["scenes"].append(mover(fallers[0],"TOP FALLER"))
        raid=r.get("raid") or {}
        if r.get("salesKnown") is not False and number(raid.get("change")):
            c=raid["change"];ep["scenes"].append(dict(label="RAID MARKET",title="Estimated consumable sales",metric=pct(c),tone=tone(c),note="Versus the previous period",voice=f"Estimated raid consumable sales {direction(c)} {speech_pct(c)} versus the previous period."))
    if len(ep["scenes"])<2:return None
    return ep
def alert_episode(latest,catalog,key,now,history_loader=None):
    stamp=latest.get("t")
    if not number(stamp) or not 0<=now.timestamp()-stamp<=3*3600:return None
    candidates=[]
    for item,row in latest.get("items",{}).items():
        if not isinstance(row,list) or len(row)<7 or not name(catalog,item):continue
        _,market,listed,_,_,avg,sold=row[:7]
        if not all(number(x) for x in (market,listed,avg,sold)) or min(market,avg)<10000 or listed<10 or sold<10 or market*sold<5_000_000:continue
        c=(market/avg-1)*100
        if abs(c)>=30:candidates.append((abs(c),item,market,avg,c,sold))
    if not candidates:return None
    candidate=None
    for row in sorted(candidates,reverse=True)[:5]:
        _,item,market,avg,c,sold=row
        if history_loader:
            shard=history_loader(int(item)%64)
            hours=(shard.get("items",{}).get(str(item)) or {}).get("h",[])
            # The latest table retains recently seen items; verify this item's price is from this snapshot.
            if not hours or hours[-1][0]!=int(stamp)//3600 or hours[-1][2]!=market:continue
        candidate=row;break
    if candidate is None:return None
    _,item,market,avg,c,sold=candidate
    title=name(catalog,item);ep=base_episode("alert",key,stamp)
    ep["scenes"]=[compare("PRICE WATCH",title,avg,market,c,f"{title} is {speech_pct(c)} {'above' if c>0 else 'below'} its seven day average.",price=True,note="Current market vs 7-day average"),
       dict(label="MARKET ACTIVITY",title=title,metric=f"{sold:,.0f}",tone="gold",note="Estimated sales in the last 24 hours",voice=f"Estimated sales over the last twenty four hours: {sold:,.0f}. Check the auction house before trading.")]
    ep["scenes"][0]["before_key"]="7D AVERAGE";ep["scenes"][0]["after_key"]="MARKET NOW"
    ep["item"]=item;return ep
def metadata(ep):
    import os
    experimental = os.environ.get("GOLDCANDLE_TEMPLATE") == "newsroom-goblin-v1"
    disclosure = "Synthetic presenter and narration." if experimental else "Synthetic narration."
    story=ep["scenes"][0];kind=ep["kind"]
    title=f"WoW Forever: {story['title']} {story['metric']} | GoldCandle {kind.title()} {ep['key']}"
    if len(title)>100:
        suffix=f" | GoldCandle {kind.title()} {ep['key']}"
        title=f"WoW Forever: {story['title']} {story['metric']}"[:100-len(suffix)].rstrip()+suffix
    first=f"{ep['type'].title()} • US PvP Horde • {ep['date']} ({ep['period']})."
    detail=" ".join(s["voice"] for s in ep["scenes"])
    desc=f"{first}\n{detail}\nMarket values and sales estimates; prices vary by auction house.\n\nTrack prices, charts and alerts with GoldCandle on Android: {PLAY}\nRecaps: {RECAP}\n{disclosure} Independent fan project.\n#WoWForever #AuctionHouse #GoldCandle #WoWGold"
    tiktok=f"{first} {story['title']}: {story['metric']}. Track your auction house — search GoldCandle on Google Play. {disclosure} #WoWForever #AuctionHouse #GoldCandle"
    day=dt.date.fromisoformat(ep["key"]);local=dt.datetime.combine(day,dt.time(12 if kind=="weekly" else 17 if kind in ("alert","raid") else 19),ET)
    return {"episode_id":ep["filename"],"source":ep["source"],"data_timestamp_utc":dt.datetime.fromtimestamp(ep["snapshot"],UTC).isoformat(),"proposed_publish_at":local.isoformat(),"youtube":{"title":title,"description":desc,"language":"en","made_for_kids":False},"tiktok":{"caption":tiktok,"language":"en","own_brand":True,"synthetic_narration":True},"alert_item":ep.get("item"),"approval_required":True,"publication_status":"awaiting_review","play_store":PLAY}
def main():
    p=argparse.ArgumentParser();p.add_argument("--kind",choices=["daily","weekly","alert","raid"],required=True);p.add_argument("--key");p.add_argument("--manual",action="store_true");p.add_argument("--out",type=pathlib.Path,default=pathlib.Path("media-output"));p.add_argument("--fixtures",type=pathlib.Path);p.add_argument("--now");p.add_argument("--capture",type=pathlib.Path);p.add_argument("--plan-only",action="store_true");args=p.parse_args()
    now=dt.datetime.fromisoformat(args.now).astimezone(UTC) if args.now else dt.datetime.now(UTC);key=args.key or key_for(args.kind,now)
    # Valid ISO date only; prevents path traversal from dispatch inputs.
    if dt.date.fromisoformat(key).isoformat()!=key:raise ValueError("invalid key")
    if not args.manual and args.kind in ("weekly","raid") and (now.date().weekday() not in ((0,) if args.kind=="weekly" else (1,4))):print("No episode scheduled today");return
    if args.kind=="alert" and key!=key_for("alert",now):raise ValueError("historical price watches require a historical snapshot")
    if not args.manual and args.kind!="alert" and key!=key_for(args.kind,now):print("Event outside current period; skipped");return
    source=f"latest/{HOUSE}.json" if args.kind=="alert" else f"recap/{HOUSE}/{'daily' if args.kind=='raid' else args.kind}-{key}.json"
    get=lambda f:json.loads((args.fixtures/f).read_text()) if args.fixtures else fetch(f)
    data=get(source); catalog=get("items.json")
    ep=alert_episode(data,catalog,key,now,lambda shard:get(f"h64/{HOUSE}/{shard}.json")) if args.kind=="alert" else recap_episode(data,catalog,args.kind,key,now,args.manual)
    if ep is None: print("No verified qualifying story");return
    args.out.mkdir(parents=True,exist_ok=True);md=metadata(ep)
    if args.capture and args.capture.is_file():ep["capture"]=str(args.capture.resolve())
    (args.out/"episode.json").write_text(json.dumps(ep,indent=2,ensure_ascii=False))
    if not args.plan_only:
        video=args.out/(ep["filename"]+".mp4");md["render"]=render(ep,video)
        md["sha256"]=hashlib.sha256(video.read_bytes()).hexdigest()
    (args.out/"publication.json").write_text(json.dumps(md,indent=2,ensure_ascii=False))
    print(json.dumps(md,ensure_ascii=False))
if __name__=="__main__":main()
