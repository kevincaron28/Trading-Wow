"""Which items the last alert videos were about, so the same item isn't alerted twice in a week (produce.py).

Read from the finished alert shows themselves (artifact goldcandle-live-alert-<day> or goldcandle-3d-alert-<day>, kept 30
days): publication.json says which item. Only shows a scheduled run on main made count; hand-started samples never post.
"""
import datetime as dt, json, os, pathlib, subprocess, tempfile


def gh(*args):
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-300:])
    return r.stdout


def names(key, days):
    """Artifact names of the alerts of the days before key that still block a repeat (an item may return after days)."""
    day = dt.date.fromisoformat(key)
    return [f"goldcandle-{f}-alert-{day - dt.timedelta(days=b)}" for b in range(1, days) for f in ("live", "3d")]


def items(key, days, ask=gh):
    """Item ids as text; empty outside GitHub Actions; None when GitHub can't be asked (then no alert is made)."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo: return set()
    out = set()
    try:
        for name in names(key, days):
            for run in ask("api", f"/repos/{repo}/actions/artifacts?name={name}&per_page=100", "--jq",
                           '.artifacts[]|select(.expired==false and .workflow_run.head_branch=="main")|.workflow_run.id').split():
                if ask("api", f"/repos/{repo}/actions/runs/{run}", "--jq", ".event").strip() == "workflow_dispatch": continue
                with tempfile.TemporaryDirectory() as tmp:
                    ask("run", "download", run, "-R", repo, "-n", name, "-D", tmp)
                    for f in pathlib.Path(tmp).rglob("publication.json"):
                        item = json.loads(f.read_text(encoding="utf-8")).get("alert_item")
                        if item is not None: out.add(str(item))
    except (RuntimeError, OSError, ValueError) as e:
        print("could not read the last alerts:", e); return None
    return out
