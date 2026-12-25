"""media/ci/apt_install.sh: a stalled apt-get is stopped and tried again, so it can't hold a show for an hour (Dec 23), and
packages kept from an earlier job are installed with no download (Dec 25)."""
import os, pathlib, re, subprocess, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE / "ci" / "apt_install.sh"
FAKE = """#!/usr/bin/env bash
case "$*" in
  *update*) exit ${UPDATE_CODE:-0} ;;
  *fix-broken*) exit 0 ;;
  *install*) n=$(($(cat "$COUNT" 2>/dev/null || echo 0) + 1)); echo $n > "$COUNT"
    if [[ $n -gt ${BAD_TRIES:-0} ]]; then
      for a in "$@"; do [[ "$a" == Dir::Cache::archives=* ]] && touch "${a#*=}/new.deb"; done
      exit 0
    fi
    [[ "$BAD" == stall ]] && exec sleep 60
    exit 1 ;;
esac
"""
DPKG = """#!/bin/sh
case "$1" in -i) [ "${KEPT:-good}" = good ] || exit 1; touch "$COUNT.dpkg" ;; esac
exit 0
"""
QUERY = """#!/bin/sh
[ -e "$COUNT.dpkg" ] && [ "${KEPT:-good}" = good ] && echo "install ok installed"
exit 0
"""


def run(keep=None, **env):
    """(exit code, apt-get install tries, seconds, files in the kept folder afterwards); keep: files there at the start."""
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        # sudo here just runs the command (and drops VAR=value words the way sudo does)
        for name, body in {"apt-get": FAKE, "dpkg": DPKG, "dpkg-query": QUERY, "sudo": '#!/bin/sh\nexec env "$@"\n'}.items():
            (d / name).write_text(body); (d / name).chmod(0o755)
        if keep is not None:
            (d / "kept").mkdir(); env["APT_KEEP"] = str(d / "kept")
            for f in keep: (d / "kept" / f).touch()
        t = time.time()
        r = subprocess.run(["bash", str(SCRIPT), "ffmpeg"], capture_output=True, text=True, timeout=50,
                           env={**os.environ, "APT_KEEP": "", "PATH": f"{d}:{os.environ['PATH']}", "COUNT": str(d / "count"), "APT_PAUSE_S": "0",
                                "APT_INSTALL_S": "1", "APT_UPDATE_S": "1", **env})
        tries = int((d / "count").read_text()) if (d / "count").exists() else 0
        return r.returncode, tries, time.time() - t, sorted(f.name for f in (d / "kept").iterdir()) if keep is not None else None


assert run()[:2] == (0, 1)                                          # the usual case: one try
code, tries, took, _ = run(BAD="stall", BAD_TRIES="1")
assert (code, tries) == (0, 2) and took < 20, (code, tries, took)   # a stalled install is cut off, the next try works
assert run(BAD="fail", BAD_TRIES="2")[:2] == (0, 3)                 # two failures, then it works
assert run(BAD="fail", BAD_TRIES="9")[:2] == (1, 3)                 # never works: the job fails, so the watch retries it
assert run(UPDATE_CODE="1")[:2] == (0, 1)                           # a refused package list doesn't stop the install
# kept packages
code, tries, _, files = run(keep=["ffmpeg.deb"], BAD="fail", BAD_TRIES="9")
assert (code, tries, files) == (0, 0, ["ffmpeg.deb"])               # installed with no download, even with the mirror down
code, tries, _, files = run(keep=[])
assert (code, tries, files) == (0, 1, ["new.deb"])                  # the first job downloads and keeps them, no leftovers
assert run(keep=["bad.deb"], KEPT="bad")[:2] == (0, 1)              # kept copies that don't install: downloaded as before

# the jobs that make a posting show use it
for wf in ("goldcandle-studio3d-show.yml", "goldcandle-studio3d-episode.yml"):
    text = (HERE.parent / ".github" / "workflows" / wf).read_text()
    assert "apt_install.sh" in text and "sudo apt-get" not in text, wf
# in the live show every job that installs packages takes the kept ones first
jobs = re.split(r"\n  (?=[a-z-]+:\n)", (HERE.parent / ".github" / "workflows" / "goldcandle-studio3d-show.yml").read_text().split("\njobs:\n")[1])
for job in jobs:
    for cmd in ("bash media/ci/apt_install.sh", "bash studio3d/ci/setup.sh"):
        assert cmd not in job or 0 <= job.find("actions/kept-packages") < job.find(cmd), job[:40]
print("apt install: ok")
