"""Which version of a running test a show gets (media/experiments.json; ROADMAP item 22 and G3). Pure Python, no imports from
the show, so the script (studio3d/show_script.py) and the results log (media/results_log.py) always agree.

A test with "every_other_day" gives the new version on its first day, today's version on the second, and so on, by the day in
the show's key. Both versions then run in the same week, with the same prices, look and other changes, so the comparison is
about the one thing that differs. A bad or missing file means no test: a show never waits for this."""
from __future__ import annotations
import datetime as dt, json, pathlib

FILE = pathlib.Path(__file__).with_name("experiments.json")


def new_version(test, kind, key):
    """True: the show gets the test's new version; False: it is the comparison; None: the test isn't about this show."""
    try: day = dt.date.fromisoformat(str(key)[:10]); start = dt.date.fromisoformat(test["start"])
    except (ValueError, KeyError, TypeError): return None
    end = dt.date.fromisoformat(test["end"]) if test.get("end") else dt.date.max
    if not start <= day <= end or (test.get("kinds") and kind not in test["kinds"]): return None
    return (day - start).days % 2 == 0 if test.get("every_other_day") else True


def runs(switch, kind, key, path=FILE):
    """True when a test with this switch gives this show its new version."""
    try: tests = json.loads(pathlib.Path(path).read_text(encoding="utf-8")).get("tests", [])
    except (OSError, ValueError, AttributeError): return False
    return any(isinstance(t, dict) and t.get("switch") == switch and new_version(t, kind, key) for t in tests)
