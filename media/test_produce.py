import unittest, datetime as dt
from produce import *
UTC=dt.timezone.utc
NOW=dt.datetime(2026,12,17,15,tzinfo=UTC)
KEY='2026-12-17'; END=dt.datetime(2026,12,17,13,tzinfo=UTC).timestamp()
CAT={'1':['Test Potion','Potion test'], '2':['Test Herb','Herbe test'], '3':['Mooncloth','Étoffe lunaire'], '4':['Arcanite Bar','Barre d’arcanite']}
def recap():
    return dict(v=1,house=113,kind='daily',key=KEY,start=END-86400,end=END,indexes=[['gl100',100,95,-5]],
                risers=[[1,20000,40000,100,200]],fallers=[[2,40000,20000,-50,350]],sparks={'1':[20000,22000,None,40000]},salesKnown=False)
class PipelineTests(unittest.TestCase):
    def test_date_before_cutoff(self):
        self.assertEqual(key_for('daily',NOW.replace(hour=13,minute=20)),'2026-12-16')
    def test_english_gold(self):
        self.assertEqual(gold(42998),'4g 29s 98c')
        self.assertEqual(speech_gold(42998),'4 gold, 30 silver')
        self.assertEqual(speech_gold(1730000),'173 gold')
        self.assertEqual(speech_gold(4250),'42 silver, 50 copper')
    def test_verified_episode(self):
        e=recap_episode(recap(),CAT,'daily',KEY,NOW)
        self.assertEqual(e['scenes'][0]['metric'],'+100%')
        self.assertEqual(e['scenes'][0]['title'],'Test Potion')
        self.assertEqual(e['scenes'][1]['label'],'MARKET INDEX')
        self.assertEqual(e['scenes'][2]['metric'],'−50%')
        self.assertEqual(len(e['scenes']),3)
        self.assertTrue(metadata(e)['approval_required'])
        self.assertIn('play.google.com',metadata(e)['youtube']['description'])
        y=metadata(e)['youtube']   # Dec 21: the show and its hook first, its own tags and hashtags
        self.assertTrue(y['description'].startswith('Gold News | Test Potion jumps 100% in a day.\nGold News is'),y['description'][:80])
        self.assertIn('GoldCandle Weekly, the podcast, on Spotify: https://open.spotify.com/show/',y['description']);self.assertIn('#Shorts',y['description']);self.assertIn('Gold News',y['tags']);self.assertIn('Test Potion',y['tags'])
        self.assertTrue(y['title'].startswith('Gold News | '))
    def test_wrong_house_or_period(self):
        for k,v in [('house',110),('end',END-1),('start',END-1),('key','2026-12-16')]:
            r=recap();r[k]=v
            with self.assertRaises(ValueError):recap_episode(r,CAT,'daily',KEY,NOW)
    def test_stale(self):
        with self.assertRaises(ValueError):recap_episode(recap(),CAT,'daily',KEY,NOW+dt.timedelta(days=3))
    def test_inconsistent_or_illiquid(self):
        r=recap();r['risers']=[[1,20000,40000,5,200]];r['fallers']=[[2,40000,20000,-50,1]]
        self.assertIsNone(recap_episode(r,CAT,'daily',KEY,NOW))
    def test_alert_seven_day_not_24_hour(self):
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,300]}}
        e=alert_episode(data,CAT,KEY,NOW)
        self.assertEqual(e['scenes'][0]['metric'],'+100%')
        # Kevin, Dec 23: the hook says the percent; the line says the price against its usual (7-day) price this week
        self.assertIn('this week',e['scenes'][0]['voice']); self.assertNotIn('percent',e['scenes'][0]['voice'])
        self.assertIn('2 gold',e['scenes'][0]['voice']); self.assertIn('4 gold',e['scenes'][0]['voice'])
        self.assertRegex(e['scenes'][0]['voice'],r'^(Market|Price) alert[.:] ')   # ROADMAP item 38: three shapes
        self.assertEqual(e['ticker'][0],('7D AVG 2g','gold'))
        self.assertEqual(e['scenes'][0]['before_key'],'7D AVERAGE')
        # Kevin, Dec 22: sold and listed drawn as two bars, the same figures the voice says
        rows=e['scenes'][1]['rows']; self.assertEqual([r['key'] for r in rows],['SOLD IN 24H','LISTED NOW'])
        for r in rows: self.assertIn(r['label'],e['scenes'][1]['voice'])
    def test_price_watch_stale_or_no_sales(self):
        self.assertIsNone(alert_episode({'t':NOW.timestamp()-14400,'items':{}},CAT,KEY,NOW))
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,-1]}}
        self.assertIsNone(alert_episode(data,CAT,KEY,NOW))
    def test_alert_item_must_be_current(self):
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,300]}}
        self.assertIsNone(alert_episode(data,CAT,KEY,NOW,lambda _: {'items':{'1':{'h':[[1,1,40000]]}}}))
        self.assertIsNotNone(alert_episode(data,CAT,KEY,NOW,lambda _: {'items':{'1':{'h':self.history()}}}))
    def history(self,high=4,sold=12,then=40000):
        """A week at 2 gold, then the last `high` hourly snapshots at the new price."""
        t=int(NOW.timestamp())//3600
        return [[t-i,1,then if i<high else 20000,50,0,sold,0] for i in range(167,-1,-1)]
    def test_alert_says_how_the_move_built_up(self):
        # Kevin, Dec 23 ("no analysis no stats"): PRICE TRAIL from the item's own hours: a day ago, hours in a row, week high
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,300]}}
        h=self.history(high=6,sold=12)
        t=int(NOW.timestamp())//3600
        for r in h:
            if r[0]>t-24: r[5]=36                      # three times the week's hourly sales in the last day
        e=alert_episode(data,CAT,KEY,NOW,lambda _: {'items':{'1':{'h':h}}})
        labels=[s['label'] for s in e['scenes']]
        self.assertEqual(labels,['PRICE WATCH','PRICE TRAIL','MARKET ACTIVITY'])
        trail=e['scenes'][1]
        self.assertEqual(trail['voice'],"A day ago it was 2 gold. It's been at least 50 percent above its average for 6 hours straight. "
                                        "This is its highest price of the week.")
        self.assertEqual((trail['before_key'],trail['after_key']),('A DAY AGO','MARKET NOW'))
        self.assertEqual(len(trail['spark']),24)
        self.assertIn('twice a normal day',e['scenes'][2]['voice'])   # 864 sold in the day against 432 a normal day
        self.assertIn("2x a normal day's sales",e['scenes'][2]['note'])
        self.assertNotIn('percent',e['scenes'][2]['voice'])
        # without the hours (no history loader), no trail and no "normal day"
        e=alert_episode(data,CAT,KEY,NOW)
        self.assertEqual([s['label'] for s in e['scenes']],['PRICE WATCH','MARKET ACTIVITY'])
        self.assertNotIn('normal day',e['scenes'][1]['voice'])
    def test_alert_must_have_held_three_hours(self):
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,300]}}
        go=lambda h:alert_episode(data,CAT,KEY,NOW,lambda _: {'items':{'1':{'h':h}}})
        self.assertIsNotNone(go(self.history(high=4)))
        self.assertIsNone(go(self.history(high=3)))
        self.assertIsNone(go(self.history(sold=4)))          # 96 sold a day before
        self.assertIsNone(go([r for r in self.history() if r[0]!=int(NOW.timestamp())//3600-2]))   # a missing hour proves nothing
    def test_alert_needs_a_big_traded_move(self):
        go=lambda market,sold:alert_episode({'t':NOW.timestamp(),'items':{'1':[10,market,50,4,35000,200000,sold]}},CAT,KEY,NOW)
        self.assertIsNotNone(go(300000,100));self.assertIsNone(go(299000,100));self.assertIsNone(go(300000,99))
        self.assertIsNotNone(go(100000,100));self.assertIsNone(go(99000,100))      # 1,000 gold traded a day
    def test_alert_not_the_same_item_again(self):
        data={'t':NOW.timestamp(),'items':{'1':[10,80000,50,4,35000,20000,300],'2':[10,60000,50,4,35000,20000,300]}}
        self.assertEqual(alert_episode(data,CAT,KEY,NOW)['item'],'1')
        self.assertEqual(alert_episode(data,CAT,KEY,NOW,recent={'1'})['item'],'2')
        self.assertIsNone(alert_episode(data,CAT,KEY,NOW,recent={'1','2'}))
    def test_alert_day_and_hours_are_eastern(self):
        at=lambda h,m=0,day=21:dt.datetime(2026,12,day,h,m,tzinfo=UTC)
        self.assertEqual(key_for('alert',at(0,30,22)),'2026-12-21')
        self.assertEqual([alert_window(at(20,59)),alert_window(at(21)),alert_window(at(0,59,22)),alert_window(at(1,0,22))],[False,True,True,False])
        self.assertTrue(alert_window(dt.datetime(2026,7,1,20,tzinfo=UTC)))         # summer time
    def test_alert_history(self):
        import alert_history as ah, os, json, pathlib
        from unittest import mock
        self.assertEqual(len(ah.names('2026-12-21',7)),12);self.assertNotIn('goldcandle-live-alert-2026-12-14',ah.names('2026-12-21',7))
        self.assertIn('goldcandle-live-alert-2026-12-15',ah.names('2026-12-21',7))
        def ask(*a):
            if a[0]=='run':
                pathlib.Path(a[a.index('-D')+1],'publication.json').write_text(json.dumps({'alert_item':'77'}));return ''
            if 'artifacts' in a[1]:return '5\n' if 'live-alert-2026-12-20' in a[1] else '6\n' if 'live-alert-2026-12-19' in a[1] else ''
            return 'repository_dispatch' if a[1].endswith('/5') else 'workflow_dispatch'
        def broken(*a):raise RuntimeError('503')
        with mock.patch.dict(os.environ,{'GITHUB_REPOSITORY':'o/r'}):
            self.assertEqual(ah.items('2026-12-21',7,ask),{'77'});self.assertIsNone(ah.items('2026-12-21',7,broken))
    def test_weekly_reset_day(self):
        # The weekly runs reset to reset (US: Tuesday 15:00 UTC) and is ready from 15:30 UTC on the reset day.
        tuesday=dt.datetime(2026,12,22,15,30,tzinfo=UTC)
        self.assertEqual(key_for('weekly',tuesday),'2026-12-22')
        self.assertEqual(key_for('weekly',tuesday.replace(hour=15,minute=29)),'2026-12-15')
        self.assertEqual(key_for('weekly',tuesday.replace(hour=13)),'2026-12-15')
        self.assertEqual(key_for('weekly',dt.datetime(2026,12,21,14,tzinfo=UTC)),'2026-12-15')  # Monday
        self.assertEqual(key_for('weekly',dt.datetime(2026,12,28,23,tzinfo=UTC)),'2026-12-22')
        # The daily of the reset day keeps its 13:30 UTC cutoff.
        self.assertEqual(key_for('daily',tuesday.replace(hour=13,minute=30)),'2026-12-22')
    def test_biggest_move_leads(self):
        r=recap();r['risers']=[[1,20000,24000,20,500]];r['fallers']=[[2,40000,10000,-75,600]]
        e=recap_episode(r,CAT,'daily',KEY,NOW)
        self.assertEqual(e['scenes'][0]['label'],'TOP FALLER')
        self.assertIn('lost more than half its value',e['scenes'][0]['voice'])
        self.assertEqual([x['label'] for x in e['scenes']],['TOP FALLER','MARKET INDEX','TOP GAINER'])
    def test_move_phrases_are_factual(self):
        self.assertEqual(move_phrase(120),'more than doubled')
        self.assertEqual(move_phrase(100),'doubled')
        self.assertEqual(move_phrase(30),'jumped 30 percent')
        self.assertEqual(move_phrase(5),'rose 5 percent')  # spoken without a trailing .0
        self.assertEqual(move_phrase(-10),'fell 10 percent')
        self.assertEqual(move_phrase(-30),'dropped 30 percent')
    def test_period_high_only_when_true(self):
        self.assertEqual(spark_extreme([1,2,3,4],4),'high')
        self.assertEqual(spark_extreme([4,3,2,1],1),'low')
        self.assertIsNone(spark_extreme([1,5,3,4],4))
        self.assertIsNone(spark_extreme([1,2,3,None],3))
    def test_raid_bars_need_consistent_counts(self):
        self.assertEqual(raid_bars(dict(soldPerDay=130,prevSoldPerDay=100,change=30))['after_label'],'130/day')
        self.assertEqual(raid_bars(dict(soldPerDay=130,prevSoldPerDay=100,change=12)),{})
        self.assertEqual(raid_bars(dict(soldPerDay=130,prevSoldPerDay=None,change=30)),{})
    def test_hook_variants_are_deterministic(self):
        a=recap_episode(recap(),CAT,'daily',KEY,NOW)['scenes'][0]['voice']
        self.assertEqual(a,recap_episode(recap(),CAT,'daily',KEY,NOW)['scenes'][0]['voice'])
        self.assertIn('Test Potion',a)
    def test_ticker_uses_only_verified_movers(self):
        r=recap();r['risers'].append([2,30000,36000,20,200]);r['risers'].append([1,30000,36000,99,100])
        e=recap_episode(r,CAT,'daily',KEY,NOW)
        self.assertEqual(e['ticker'],[('TEST HERB +20%','up')])
    def test_cooldown_card_only_on_a_day_it_pays(self):
        # [recipe, item, seconds, group, profit, cost, sell, sold/day, worth, materials]
        cd=dict(best=10487,rows=[[10487,3,342000,0,850000,2000000,3000000,12,1,[[2,2,1000000]]],[9840,4,169200,310,-5000,400000,400000,30,0,[]]])
        r=recap();r['crafts']=dict(found=1,stillProfitable=1,rows=[[1,END,90000,30,90000,30]]);r['cooldowns']=cd;r['sparks']['3']=[2e6,2.5e6,None,3e6]
        e=recap_episode(r,CAT,'daily',KEY,NOW)
        card=next(s for s in e['scenes'] if s['label']=='COOLDOWN PICK')
        self.assertEqual((card['title'],card['metric']),('Mooncloth','+85g'))
        self.assertEqual((card['before'],card['after'],card['before_label'],card['after_label']),(2000000,2850000,'200g','285g'))
        self.assertEqual((card['before_key'],card['after_key']),('MATERIALS','SELLS FOR'))
        self.assertEqual(card['note'],'≈ 21g 47s a day • 2× Test Herb at 100g • every 95 h, after the AH cut')   # 850,000 × 24 / 95
        self.assertEqual(card['spark'],[2e6,2.5e6,None,3e6])
        self.assertIn('Mooncloth',card['voice'])
        self.assertEqual(e['ticker'][0],('COOLDOWN MOONCLOTH +85g','up'))
        top=next(s for s in e['scenes'] if s['label']=='TOP CRAFT')
        self.assertNotIn('cooldown',top['voice'].lower())
        # Not worth it (the collector said so), or no best: no card and no ticker entry.
        for best,worth in [(10487,0),(None,1)]:
            r2=recap();r2['crafts']=r['crafts'];r2['cooldowns']=dict(best=best,rows=[[10487,3,342000,0,850000,2000000,3000000,12,worth,[]]])
            e2=recap_episode(r2,CAT,'daily',KEY,NOW)
            self.assertNotIn('COOLDOWN PICK',[s['label'] for s in e2['scenes']])
            self.assertFalse(any(t[0].startswith('COOLDOWN') for t in e2['ticker']))
        self.assertIsNone(cooldown_pick(None,CAT))
        # The best cooldown is the top craft itself: its card gets the materials, the bars and the price line.
        r3=recap();r3['crafts']=dict(found=1,stillProfitable=1,rows=[[3,END,850000,42,850000,42]]);r3['cooldowns']=cd
        e3=recap_episode(r3,CAT,'daily',KEY,NOW)
        c3=next(s for s in e3['scenes'] if s['label']=='TOP CRAFT')
        self.assertTrue(c3['voice'].endswith("It is also today's best cooldown."))
        self.assertEqual((c3['before_key'],c3['after']),('MATERIALS',2850000))
        self.assertNotIn('COOLDOWN PICK',[s['label'] for s in e3['scenes']])
    def test_yesterdays_cooldown_gives_way_to_the_next_best(self):
        # Mooncloth was the pick on Dec 29 and 30: who took it on the 29th has days to wait (ROADMAP P30-6)
        import track_record
        first=[10487,3,342000,0,850000,2000000,3000000,12,1,[[2,2,1000000]]];second=[9840,2,169200,310,124284,105732,242122,682,1,[[1,1,100000]]];poor=[9949,1,82800,310,3719,27929,33314,1159,0]
        cd=dict(best=10487,rows=[first,poor,second])
        self.assertEqual(cooldown_pick(cd,CAT)[1],3);self.assertEqual(cooldown_pick(cd,CAT,{"1"})[1],3)
        self.assertEqual(cooldown_pick(cd,CAT,{"3"})[1],2);self.assertIsNone(cooldown_pick(cd,CAT,{"3","2"}))
        def pick(yesterday):
            r=recap();r['cooldowns']=cd;ep=recap_episode(r,CAT,'daily',KEY,NOW,manual=True,yesterday=yesterday)
            return next((s for s in ep['scenes'] if s['label']=='COOLDOWN PICK'),None)
        shown=lambda item,label='COOLDOWN PICK':dict(timeline=[dict(role='story',scene=dict(label=label,icon_item=item,voice='Cooldown pick.')),dict(role='sign',scene=None)])
        self.assertEqual(track_record.cooldowns(shown(3)),{"3"});self.assertEqual(track_record.cooldowns(None),set())
        self.assertEqual(track_record.cooldowns(dict(timeline=[dict(scene=dict(label='TOP CRAFT',icon_item=3,voice="Best craft. It is also today's best cooldown."))])),{"3"})
        self.assertEqual(pick(None)['icon_item'],3);self.assertEqual(pick(lambda:track_record.cooldowns(shown(1)))['icon_item'],3)
        other=pick(lambda:track_record.cooldowns(shown(3)));self.assertEqual(other['icon_item'],2);self.assertNotIn('Best cooldown',other['voice'])
        def down():raise OSError("no artifact")
        self.assertEqual(pick(down)['icon_item'],3)   # a slow or failed download never changes the show
    def test_cooldown_card_survives_a_busy_day(self):
        # Dec 21 dry run on the real daily: a flip and a top craft filled the word budget and dropped the card the live
        # show is meant to air. On a paying day the cooldown pick outranks them.
        r=recap();r['salesKnown']=True;r['volume']=dict(perDay=7.7e9,prevPerDay=7.5e9,change=2.6)
        r['flips']=dict(found=3,paid=2,reached=2,rows=[[1,END,20000,40000,18000,40000,5,1,200]])
        r['crafts']=dict(found=1,stillProfitable=1,rows=[[2,END,90000,30,90000,30]])
        r['cooldowns']=dict(best=10487,rows=[[10487,3,342000,0,850000,2000000,3000000,12,1,[[2,2,1000000]]]])
        e=recap_episode(r,CAT,'daily',KEY,NOW)
        self.assertIn('COOLDOWN PICK',[s['label'] for s in e['scenes']])
        self.assertLessEqual(sum(words(s['voice']) for s in e['scenes']),WORD_BUDGET['daily'])
    def test_news_ticker_has_headline_and_verified_market(self):
        # Dec 19: the news wire only repeated "GOLDCANDLE MARKET NEWS".
        ep={'scenes':[{'title':'A Letter From the WoW Forever Team'}]}
        t=news_ticker(ep,recap(),CAT,KEY,NOW)
        self.assertEqual(t,[('BLIZZARD: A LETTER FROM THE WOW FOREVER TEAM','gold'),('GOLDCANDLE 100 −5.0% IN 24H','down'),
                            ('TEST POTION +100%','up'),('TEST HERB −50%','down')])
        r=recap();r['house']=110   # a recap that fails its checks shows nothing but the headline
        self.assertEqual(news_ticker(ep,r,CAT,KEY,NOW),t[:1])
        self.assertEqual(news_ticker(ep,None,CAT,KEY,NOW),t[:1])
    def test_metadata_discloses_presenter(self):
        from unittest.mock import patch
        e=recap_episode(recap(),CAT,'daily',KEY,NOW)
        with patch.dict('os.environ',{'GOLDCANDLE_TEMPLATE':'broadcast-v2-anchor'}):
            self.assertIn('cartoon presenter',metadata(e)['youtube']['description'])
        with patch.dict('os.environ',{},clear=True):
            self.assertIn('Synthetic narration',metadata(e)['youtube']['description'])
            self.assertTrue(metadata(e)['tiktok']['ai_generated_content_label'])
class ScreenTextTests(unittest.TestCase):
    def test_written_copy_uses_symbols(self):
        from produce import screen_text
        self.assertEqual(screen_text("up 44 percent. The GoldCandle one hundred index rose 3.4 percent over twenty four hours"),
                         "up 44%. The GoldCandle 100 index rose 3.4% over 24 hours")
class MoreInfoTests(unittest.TestCase):
    """Kevin, Dec 23: "include more information in some shows" (index board, full raid shopping list)."""
    def test_index_board_has_the_goldcandle_100_and_the_sectors_that_moved_most(self):
        r={"indexes":[["herbs",100,97,-3.0],["ores",100,108,8.0],["cloth",100,100.5,0.5],["elemental",100,95,-5.0],["raidprep",100,80,-20.0]]}
        b=sector_board(r,"in 24 hours",["gl100",100,99.4,-0.6])
        self.assertEqual([x["key"] for x in b["rows"]],["GoldCandle 100","Ore","Elemental mats","Herbs"])   # raid prep and small moves out
        self.assertEqual(b["voice"],"The market fell 0.6 percent: ore up 8, elemental mats down 5.")   # Dec 28: two are said, one each way
        self.assertEqual(b["copy"],"The GoldCandle one hundred fell 0.6 percent: ore up 8, elemental mats down 5, herbs down 3.")
        self.assertEqual([x["label"] for x in b["rows"]],["−0.6%","+8.0%","−5.0%","−3.0%"])
        self.assertTrue(all(x["bare"] for x in b["rows"][1:]))
        # Dec 26 on air: "up 4" for a +3.5% on the card, and no light on that row. Now the row lights when it is said.
        import broadcast_v2 as v2, spoken_money as SM
        b=sector_board({"indexes":[["ores",100,96,-4.0],["consumables",100,103.5,3.5],["elemental",100,101.9,1.9]]},"in 24 hours",["gl100",100,101.3,1.3])
        said=SM.say(b["voice"]);self.assertEqual(said,"The market rose 1.3 percent: ore down 4, consumables up 3.5.")
        lit=[p for _,p in v2.card_cues(b,[(i*.3,i*.3+.2,w) for i,w in enumerate(said.split())])]
        self.assertEqual([p for p in lit if p.startswith("row")],["row1","row2"])
        same=sector_board({"indexes":[["ores",100,109,9.0],["herbs",100,105,5.0],["cloth",100,103,3.0]]},"in 24 hours",["gl100",100,101.3,1.3])
        self.assertEqual(same["voice"],"The market rose 1.3 percent: ore up 9, herbs up 5.")   # nothing went the other way: the two biggest

    def test_the_description_says_the_index_once(self):
        ep=dict(scenes=[dict(label="TOP GAINER",title="X",metric="+46%",voice="X jumped."),dict(label="MARKET INDEX",title="GoldCandle 100",metric="+1.3%",voice="Index line."),dict(label="INDEX BOARD",title="GoldCandle indexes",metric="+1.3%",voice="The market rose 1.3 percent: ore down 4.",copy="The GoldCandle one hundred rose 1.3 percent: ore down 4.")],
                kind="daily",type="DAILY MARKET",date="DEC 26, 2026",period="24H",key="2026-12-26",filename="f",source="s",snapshot=1798322400)
        d=metadata(ep)["youtube"]["description"];self.assertNotIn("Index line.",d);self.assertIn("The GoldCandle 100 rose 1.3%: ore down 4.",d)
        self.assertIsNone(sector_board({"indexes":[["herbs",100,97,-3.0]]},"in 24 hours",["gl100",100,99.4,-0.6]))   # one sector: no board

    def test_raid_list_names_every_item_with_its_price(self):
        cat={"1":["Flask of Supreme Power"],"2":["Major Mana Potion"],"3":["Flask of the Titans"]}
        b=raid_list([(1,700,197500,-46.0),(2,6000,12000,0.4),(3,300,188500,-43.0)],cat,[None,0,0,-36.0],"2026-12-23")
        self.assertEqual(b["voice"],"Busiest on the list: Flask of Supreme Power, 19 gold, 75 silver; Major Mana Potion, 1 gold, 20 silver; Flask of the Titans, 18 gold, 85 silver.")
        self.assertEqual([x["label"] for x in b["rows"]],["19g 75s","1g 20s","18g 85s"])
        self.assertEqual(b["note"],"Raid prep index −36% in 24h • busiest first")   # Grix's call goes by the whole basket
        self.assertEqual([x["tone"] for x in b["rows"]],["down",None,"down"])

    def test_switch_off(self):
        import os
        os.environ["GOLDCANDLE_MORE_INFO"]="off"
        try:self.assertFalse(more_info())
        finally:os.environ.pop("GOLDCANDLE_MORE_INFO",None)
        self.assertTrue(more_info())
if __name__=='__main__':unittest.main()
