"""The weekly episode runs from one US weekly reset to the next (Tuesday 15:00 UTC), and older Monday weeks still work."""
import datetime as dt, json, os, pathlib, re, tempfile, textwrap, unittest
from produce import base_episode, check_recap, key_for, metadata, recap_episode, weekly_end, weekly_period
from publish import MAX_AGE, Refused, check_fresh
import ready_post

UTC = dt.timezone.utc
CAT = {'1': ['Test Potion', 'Potion test'], '2': ['Test Herb', 'Herbe test']}
ROOT = pathlib.Path(__file__).resolve().parent.parent
RESET = dt.datetime(2026, 12, 22, 15, tzinfo=UTC)

def weekly(key, end):
    return dict(v=1, house=113, kind='weekly', key=key, start=end - 7 * 86400, end=end, indexes=[['gl100', 100, 95, -5]],
                risers=[[1, 20000, 40000, 100, 200]], fallers=[[2, 40000, 20000, -50, 350]], sparks={'1': [20000, 22000, None, 40000]}, salesKnown=False)

class WeeklyResetTests(unittest.TestCase):
    def test_reset_week_validates(self):
        end = RESET.timestamp()
        self.assertEqual(weekly_end('2026-12-22'), end)
        e = recap_episode(weekly('2026-12-22', end), CAT, 'weekly', '2026-12-22', RESET + dt.timedelta(minutes=40))
        self.assertEqual(e['period'], '7D • RESET TO RESET 15:00 UTC')
        self.assertEqual(e['date'], 'DEC 22, 2026')
        self.assertEqual(e['filename'], 'goldcandle-113-weekly-2026-12-22')
        md = metadata(e)
        self.assertEqual(md['data_timestamp_utc'], '2026-12-22T15:00:00+00:00')
        # Proposed for noon Toronto time on the reset day, after the recap is ready (17:00 UTC in winter).
        self.assertEqual(md['proposed_publish_at'], '2026-12-22T12:00:00-05:00')
        self.assertIn('RESET TO RESET', md['youtube']['description'])

    def test_wrong_period_is_refused(self):
        end = RESET.timestamp()
        for start, stop in [(end - 7 * 86400 - 7200, end - 7200), (end - 6 * 86400, end)]:
            r = weekly('2026-12-22', stop); r['start'] = start
            with self.assertRaises(ValueError): check_recap(r, 'weekly', '2026-12-22', RESET + dt.timedelta(hours=1))
        with self.assertRaises(ValueError):  # the recap is not out before the reset
            check_recap(weekly('2026-12-22', end), 'weekly', '2026-12-22', RESET - dt.timedelta(minutes=5))

    def test_old_monday_week_still_validates(self):
        end = dt.datetime(2026, 12, 14, 13, tzinfo=UTC).timestamp()
        self.assertEqual(weekly_end('2026-12-14'), end)
        e = recap_episode(weekly('2026-12-14', end), CAT, 'weekly', '2026-12-14', RESET, manual=True)
        self.assertEqual(e['period'], '7D • ENDS 13:00 UTC')
        self.assertEqual(weekly_period(end), '7D • ENDS 13:00 UTC')

    def test_post_by_is_the_next_reset(self):
        self.assertEqual(MAX_AGE['weekly'], dt.timedelta(days=7))
        md = {'episode_id': 'goldcandle-3d-weekly-2026-12-22', 'data_timestamp_utc': '2026-12-22T15:00:00+00:00'}
        self.assertIsNone(check_fresh(md, dt.datetime(2026, 12, 29, 14, 59, tzinfo=UTC)))
        self.assertIn("Posting late", check_fresh(md, dt.datetime(2026, 12, 29, 15, 1, tzinfo=UTC)))
        t = ready_post.post_by(md, 'weekly')
        self.assertEqual((t.isoformat(), t.tzname()), ('2026-12-29T10:00:00-05:00', 'EST'))
        # In summer the same reset is 11:00 AM Toronto time.
        t = ready_post.post_by({'data_timestamp_utc': '2027-06-01T15:00:00+00:00'}, 'weekly')
        self.assertEqual(t.isoformat(), '2027-06-08T11:00:00-04:00')

def plan(workflow, now, event='schedule', **env):
    """Run a workflow's plan step (the Python between <<'PY' and PY) at `now`, and return the episodes it picks."""
    text = (ROOT / '.github' / 'workflows' / workflow).read_text()
    code = textwrap.dedent(re.search(r"python - <<'PY'\n(.*?)\n\s*PY\n", text, re.S).group(1))
    code = code.replace('now=d.datetime.now(d.timezone.utc)', 'now=NOW')
    code = code.split('keep=[]')[0] + '\nwith open(e["GITHUB_OUTPUT"],"a") as f:f.write("matrix="+json.dumps(rows)+"\\n")\n' if 'keep=[]' in code else code
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / 'out'; out.write_text('')
        old = {k: os.environ.get(k) for k in ('EVENT', 'ACTION', 'HOUSE', 'EVENT_KIND', 'EVENT_KEY', 'INPUT_KIND', 'INPUT_KEY', 'GITHUB_OUTPUT', 'SHOW')}
        os.environ.update({'EVENT': event, 'ACTION': '', 'HOUSE': '', 'EVENT_KIND': '', 'EVENT_KEY': '', 'INPUT_KIND': '', 'INPUT_KEY': '', 'GITHUB_OUTPUT': str(out), 'SHOW': '3d', **env})
        cwd = os.getcwd(); os.chdir(tmp)  # no GOLDCANDLE_EPISODES_PAUSED here
        try: exec(compile(code, workflow, 'exec'), {'NOW': now})
        finally:
            os.chdir(cwd)
            for k, v in old.items():
                if v is None: os.environ.pop(k, None)
                else: os.environ[k] = v
        return json.loads(out.read_text().split('matrix=', 1)[1])

class DailyDayEndTests(unittest.TestCase):
    """22 Dec 2026 is the first day ending at 12:00 UTC: it starts where 21 Dec ended (13:00 UTC) and is 23 hours long
    (Dec 22: the show picker refused the collector's recap with "recap period mismatch")."""
    def daily(self, key, start, end):
        return dict(v=1, house=113, kind='daily', key=key, start=start, end=end)

    def test_change_day_is_23_hours(self):
        start = dt.datetime(2026, 12, 21, 13, tzinfo=UTC).timestamp(); end = dt.datetime(2026, 12, 22, 12, tzinfo=UTC).timestamp()
        check_recap(self.daily('2026-12-22', start, end), 'daily', '2026-12-22', dt.datetime(2026, 12, 22, 13, 20, tzinfo=UTC))
        with self.assertRaises(ValueError):
            check_recap(self.daily('2026-12-22', end - 86400, end), 'daily', '2026-12-22', dt.datetime(2026, 12, 22, 13, 20, tzinfo=UTC))

    def test_days_either_side_are_24_hours(self):
        for key, hour, now in [('2026-12-21', 13, dt.datetime(2026, 12, 21, 14, tzinfo=UTC)), ('2026-12-23', 12, dt.datetime(2026, 12, 23, 13, tzinfo=UTC))]:
            end = dt.datetime.fromisoformat(key).replace(hour=hour, tzinfo=UTC).timestamp()
            check_recap(self.daily(key, end - 86400, end), 'daily', key, now)

class WorkflowPlanTests(unittest.TestCase):
    def test_weekly_on_reset_day_after_the_recap(self):
        for wf in ('goldcandle-media.yml', 'goldcandle-studio3d-episode.yml'):
            weekly = lambda now: [r['key'] for r in plan(wf, now) if r['kind'] == 'weekly']
            self.assertEqual(weekly(dt.datetime(2026, 12, 22, 17, 12, tzinfo=UTC)), ['2026-12-22'], wf)
            self.assertEqual(weekly(dt.datetime(2026, 12, 22, 23, 12, tzinfo=UTC)), ['2026-12-22'], wf)
            self.assertEqual(weekly(dt.datetime(2026, 12, 22, 14, 12, tzinfo=UTC)), [], wf)  # before the reset
            self.assertEqual(weekly(dt.datetime(2026, 12, 21, 14, 12, tzinfo=UTC)), [], wf)  # Monday: no weekly any more
            self.assertEqual(weekly(dt.datetime(2026, 12, 23, 2, 12, tzinfo=UTC)), [], wf)
            # The daily and the Tuesday raid show are unchanged on the reset day.
            kinds = {r['kind']: r['key'] for r in plan(wf, dt.datetime(2026, 12, 22, 17, 12, tzinfo=UTC))}
            self.assertEqual((kinds['daily'], kinds['raid']), ('2026-12-22', '2026-12-22'), wf)

    def test_manual_weekly_defaults_to_the_last_reset(self):
        rows = plan('goldcandle-media.yml', dt.datetime(2026, 12, 24, 9, tzinfo=UTC), event='workflow_dispatch', INPUT_KIND='weekly')
        self.assertEqual(rows, [{'kind': 'weekly', 'key': '2026-12-22'}])
        rows = plan('goldcandle-studio3d-episode.yml', dt.datetime(2026, 12, 22, 15, 10, tzinfo=UTC), event='workflow_dispatch', INPUT_KIND='weekly')
        self.assertEqual(rows, [{'kind': 'weekly', 'key': '2026-12-15'}])

    def test_recap_event_starts_the_weekly(self):
        rows = plan('goldcandle-media.yml', dt.datetime(2026, 12, 22, 15, 45, tzinfo=UTC), event='repository_dispatch', ACTION='recap-published', HOUSE='113', EVENT_KIND='weekly', EVENT_KEY='2026-12-22')
        self.assertEqual(rows, [{'kind': 'weekly', 'key': '2026-12-22'}])
        self.assertEqual(key_for('weekly', dt.datetime(2026, 12, 22, 15, 45, tzinfo=UTC)), '2026-12-22')

if __name__ == '__main__':
    unittest.main()
