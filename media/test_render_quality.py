"""Fast preview renders (studio3d/render_quality.py) and the rule that posted episodes keep full quality."""
import os, pathlib, re, sys, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'studio3d'))
import render_quality as rq  # noqa: E402

WF = (ROOT / '.github' / 'workflows' / 'goldcandle-studio3d-episode.yml').read_text()


def quality_for(event, ref, quality=''):
    """Evaluate the workflow's GOLDCANDLE_RENDER_QUALITY expression for one run."""
    expr = re.search(r"GOLDCANDLE_RENDER_QUALITY: \$\{\{ (.*) \}\}", WF).group(1)
    py = (expr.replace('&&', ' and ').replace('||', ' or ').replace('!=', ' != ').replace('==', ' == ')
              .replace('inputs.quality', 'Q').replace('github.ref_name', 'REF').replace('github.event_name', 'EV'))
    return eval(py, {}, {'Q': quality, 'REF': ref, 'EV': event})


class PlanTests(unittest.TestCase):
    def test_final_is_unchanged(self):
        p = rq.plan('final', 1080, 20)
        self.assertEqual((p['engine'], p['size'], p['samples'], p['hd'], p['simplify']), ('CYCLES', 1080, 20, True, None))

    def test_preview_is_lighter(self):
        p = rq.plan('preview', 1080, 20)
        self.assertEqual((p['engine'], p['size'], p['samples'], p['simplify']), ('CYCLES', 720, 8, 1))
        self.assertLessEqual(p['bounces']['max_bounces'], 4)
        self.assertEqual(rq.plan('preview', 540, 4)['size'], 540)   # never larger or slower than asked
        self.assertEqual(rq.plan('preview', 540, 4)['samples'], 4)

    def test_eevee(self):
        p = rq.plan('eevee')
        self.assertEqual((p['engine'], p['size']), ('BLENDER_EEVEE_NEXT', 720))

    def test_unknown_or_unset_means_final(self):
        old = os.environ.pop('GOLDCANDLE_RENDER_QUALITY', None)
        try:
            self.assertEqual(rq.pick(None), 'final')
            self.assertEqual(rq.pick('ultra'), 'final')
            os.environ['GOLDCANDLE_RENDER_QUALITY'] = 'Preview'
            self.assertEqual(rq.pick(None), 'preview')
            self.assertEqual(rq.pick('final'), 'final')   # the argument wins over the environment
        finally:
            os.environ.pop('GOLDCANDLE_RENDER_QUALITY', None)
            if old is not None: os.environ['GOLDCANDLE_RENDER_QUALITY'] = old


class WorkflowTests(unittest.TestCase):
    def test_runs_that_post_render_full_quality(self):
        self.assertEqual(quality_for('schedule', 'main'), 'final')
        self.assertEqual(quality_for('repository_dispatch', 'main'), 'final')

    def test_everything_else_previews_unless_asked(self):
        self.assertEqual(quality_for('workflow_dispatch', 'main', 'auto'), 'preview')
        self.assertEqual(quality_for('workflow_dispatch', 'claude/x', 'auto'), 'preview')
        self.assertEqual(quality_for('push', 'studio3d-continue'), 'preview')
        self.assertEqual(quality_for('workflow_dispatch', 'claude/x', 'final'), 'final')
        self.assertEqual(quality_for('workflow_dispatch', 'main', 'eevee'), 'eevee')

    def test_render_step_uses_the_setting(self):
        self.assertIn("render_quality.py", WF)                      # a change to it re-runs Grix's test render
        shard = (ROOT / 'studio3d' / 'render_shard.py').read_text()
        self.assertIn("rq.apply(s, a.quality", shard)
        self.assertNotIn("s.render.engine = 'CYCLES'", shard)       # all engine settings live in render_quality.py


if __name__ == '__main__':
    unittest.main()
