"""media/ci/apt_install.sh: a stalled apt-get is stopped and tried again, so it can't hold a show for an hour (Dec 23)."""
import os, pathlib, subprocess, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE / "ci" / "apt_install.sh"
FAKE = """#!/usr/bin/env bash
case "$*" in
  *update*) exit ${UPDATE_CODE:-0} ;;
  *install*) n=$(($(cat "$COUNT" 2>/dev/null || echo 0) + 1)); echo $n > "$COUNT"
    [[ $n -gt ${BAD_TRIES:-0} ]] && exit 0
    [[ "$BAD" == stall ]] && exec sleep 60
    exit 1 ;;
esac
"""


def run(**env):
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        # sudo here just runs the command (and drops VAR=value words the way sudo does)
        for name, body in {"apt-get": FAKE, "dpkg": "#!/bin/sh\nexit 0\n", "sudo": '#!/bin/sh\nexec env "$@"\n'}.items():
            (d / name).write_text(body); (d / name).chmod(0o755)
        t = time.time()
        r = subprocess.run(["bash", str(SCRIPT), "ffmpeg"], capture_output=True, text=True, timeout=50,
                           env={**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "COUNT": str(d / "count"), "APT_PAUSE_S": "0",
                                "APT_INSTALL_S": "1", "APT_UPDATE_S": "1", **env})
        return r.returncode, int((d / "count").read_text()), time.time() - t


assert run()[:2] == (0, 1)                                          # the usual case: one try
code, tries, took = run(BAD="stall", BAD_TRIES="1")
assert (code, tries) == (0, 2) and took < 20, (code, tries, took)   # a stalled install is cut off, the next try works
assert run(BAD="fail", BAD_TRIES="2")[:2] == (0, 3)                 # two failures, then it works
assert run(BAD="fail", BAD_TRIES="9")[:2] == (1, 3)                 # never works: the job fails, so the watch retries it
assert run(UPDATE_CODE="1")[:2] == (0, 1)                           # a refused package list doesn't stop the install

# the jobs that make a posting show use it
for wf in ("goldcandle-studio3d-show.yml", "goldcandle-studio3d-episode.yml"):
    text = (HERE.parent / ".github" / "workflows" / wf).read_text()
    assert "apt_install.sh" in text and "sudo apt-get" not in text, wf
print("apt install: ok")
