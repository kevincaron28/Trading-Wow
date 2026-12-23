# Every 5 minutes while Kevin is signed in: keeps the render Ubuntu awake and, when its runner service is up,
# sets the repository variable GOLDCANDLE_PC_HEARTBEAT to the current Unix time. The render workflow sends shards to
# the PC only while that heartbeat is less than 10 minutes old, so a PC that is off or asleep is simply skipped.
# Dec 22 (Kevin: "only use my pc if im not using it to play"): while a game from games.txt is running, no heartbeat is
# sent, so new renders skip the PC within 10 minutes, and gaming.txt (read by studio3d/ci/pc_guard.sh inside WSL) tells a
# render that is already running to stop and hand its frames back to GitHub.
param([string]$Distro = 'GoldCandleRender', [string]$Repo = 'kevincaron28/trading-wow', [string]$Gh = 'gh')
$env:WSL_UTF8 = '1'
$names = @()
$list = Join-Path $PSScriptRoot 'games.txt'
if (Test-Path $list) { $names = Get-Content $list | Where-Object { $_ -and -not $_.StartsWith('#') } | ForEach-Object { $_.Trim().ToLower() } }
$playing = Get-Process -ErrorAction SilentlyContinue | Where-Object { $names -contains ($_.ProcessName.ToLower() + '.exe') } | Select-Object -First 1
$state = Join-Path (Split-Path $PSScriptRoot -Parent) 'gaming.txt'
$now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds().ToString()
if ($playing) {
  Set-Content -Path $state -Value "$now playing $($playing.ProcessName)" -Encoding ascii
  exit 0
}
Set-Content -Path $state -Value "$now free" -Encoding ascii
$alive = Get-CimInstance Win32_Process -Filter "Name='wsl.exe'" | Where-Object { $_.CommandLine -match "-d $Distro" -and $_.CommandLine -match 'sleep infinity' }
if (-not $alive) { Start-Process -WindowStyle Hidden wsl.exe -ArgumentList "-d $Distro --exec /bin/sleep infinity" }
$unit = "actions.runner.$($Repo -replace '/','-').kevin-pc-render.service"
& wsl.exe -d $Distro -u root -- systemctl is-active --quiet $unit
if ($LASTEXITCODE -eq 0) {
  & $Gh variable set GOLDCANDLE_PC_HEARTBEAT -R $Repo --body ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds().ToString()) *> $null
}
