# GoldCandle render runner on Kevin's PC

Kevin's PC (GTX 1060 6 GB, 16 GB RAM) is an extra, private GitHub Actions runner for the heavy 3D renders.
The render jobs are bash + Linux Blender, so the runner lives in its own WSL2 Ubuntu 24.04 (`GoldCandleRender`),
stored on `D:\GoldCandleRunner` because C: is short on space. Everything is free.

## How the workflows use it

`goldcandle-studio3d-episode.yml` has a small `where` job that runs just before the render shards:

- While the PC is on and its runner service is up, the heartbeat task sets the repository variable
  `GOLDCANDLE_PC_HEARTBEAT` (Unix time) every 5 minutes.
- Heartbeat under 10 minutes old: the first `GOLDCANDLE_PC_SHARDS` shards (default 4 of 16) of each episode run on the
  PC (`runs-on: [self-hosted, linux, x64, goldcandle-render]`), on its GPU through CUDA. The rest stay on GitHub.
- No fresh heartbeat (PC off, asleep, or signed out): every shard runs on GitHub's ubuntu runners, as before.
- `GOLDCANDLE_PC_RENDER=off` (repository variable) keeps all renders on GitHub without touching the PC.
- Pull requests never route to the PC. The repository is public, so fork pull requests from every outside
  contributor need Kevin's approval before any workflow runs (`fork-pr-contributor-approval` =
  `all_external_contributors`). Don't approve a stranger's pull request that changes `.github/workflows`.

If the PC goes off in the middle of a solo episode's render, its queued shards wait for it to come back; cancel and
re-run the workflow to put them on GitHub.

Live shows (`goldcandle-studio3d-show.yml`) work differently: the PC takes a third of the frames in a run of its own
(`goldcandle-pc-frames.yml`) and hands them in as twelve pieces (Dec 22). If it doesn't start within 15 minutes or goes quiet, the
show cancels that run and renders the missing pieces on GitHub by itself (`studio3d/render_split.py`).
`GOLDCANDLE_SHOW_PC_JOBS=0` keeps live shows on GitHub.

## Gaming and the graphics card (Dec 22)

Kevin: "can we only use my pc if im not using it to play? so we dont burn my graphics card".

- While a game from `games.txt` runs, `heartbeat.ps1` sends no heartbeat (new renders skip the PC within 10 minutes) and
  writes `D:\GoldCandleRunner\gaming.txt`.
- `studio3d/ci/pc_guard.sh` runs before and during each piece of a live show: a game (Windows' process list, or
  `gaming.txt`), or another program keeping the card over 30% busy, stops the PC's run and GitHub renders the rest.
- Heat: at 80°C the next piece waits until the card is back to 70°C (up to 15 minutes); at 87°C a piece stops at once.
  A run never renders for more than 2 hours. Change these with the `PC_GUARD_*` names at the top of `pc_guard.sh`.
- To protect another game, add its Windows process name (Task Manager > Details) to `games.txt`.
- After changing `heartbeat.ps1` or `games.txt`, copy both to `D:\GoldCandleRunner\scripts` (install.ps1 `prepare`
  does this, or copy them by hand).

## Install (scripts in this folder, `install.ps1`)

1. `prepare` (no admin): copies the scripts to `D:\GoldCandleRunner\scripts`, downloads and checksums the official
   Ubuntu image, puts **Install GoldCandle render runner** on the desktop and a logon task that runs `finish`.
2. `admin` (the desktop shortcut, one Windows Yes): installs WSL, then one restart.
3. `finish` (runs by itself at the next sign-in): imports Ubuntu on D:, adds the `runner` user and systemd,
   registers the runner (the registration token is piped from `gh` straight into `config.sh` and never printed),
   installs it as a systemd service, and adds the 5-minute heartbeat task (hidden, no window).

`install.ps1 -Stage status` shows where things stand; the log is `D:\GoldCandleRunner\install.log`.

## Remove

`wsl --unregister GoldCandleRender`, delete the two `GoldCandle runner*` scheduled tasks and `D:\GoldCandleRunner`,
then remove the runner under the repository's Settings > Actions > Runners.
