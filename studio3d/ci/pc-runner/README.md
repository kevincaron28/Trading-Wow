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

Live shows (`goldcandle-studio3d-show.yml`) work differently: the PC takes a quarter of the frames in a run of its own
(`goldcandle-pc-frames.yml`) and hands them in as six pieces. If it doesn't start within 15 minutes or goes quiet, the
show cancels that run and renders the missing pieces on GitHub by itself (`studio3d/render_split.py`).
`GOLDCANDLE_SHOW_PC_JOBS=0` keeps live shows on GitHub.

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
