import pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render_redo as rr
import render_split as rs
import render_resume as rz


class RedoTest(unittest.TestCase):
    def test_only_parts_without_frames(self):
        jobs = rs.github_jobs(240, 8, pc=False)
        names = [rr.artifact_name(j) for j in jobs if j["shard"] != 1] + ["show-plan", "show-anchor-stage"]
        self.assertEqual([j["shard"] for j in rr.to_redo(jobs, names)], [1])

    def test_nothing_to_redo(self):
        jobs = rs.github_jobs(120, 8, pc=True)
        self.assertEqual(rr.to_redo(jobs, [rr.artifact_name(j) for j in jobs]), [])

    def test_keeps_the_part_as_it_was(self):
        # a resumed show's parts render from missing.json: the redo must keep that
        jobs = rz.jobs(list(range(50)), 8)
        redo = rr.to_redo(jobs, [])
        self.assertEqual(redo, jobs)
        self.assertTrue(all(j["ranges"] == "missing" for j in redo))

    def test_name_matches_the_workflow(self):
        wf = (pathlib.Path(__file__).resolve().parents[1] / ".github/workflows/goldcandle-studio3d-show.yml").read_text()
        self.assertIn("name: show-frames-${{ matrix.job.anchor }}-${{ matrix.job.shard }}", wf)
        self.assertEqual(rr.artifact_name({"anchor": "stage", "shard": 7}), "show-frames-stage-7")


if __name__ == "__main__":
    unittest.main()
