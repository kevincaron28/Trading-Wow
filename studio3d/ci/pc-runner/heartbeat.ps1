# Every 5 minutes while Kevin is signed in: keeps the render Ubuntu awake and, when its runner service is up,
# sets the repository variable GOLDCANDLE_PC_HEARTBEAT to the current Unix time. The render workflow sends shards to
# the PC only while that heartbeat is less than 10 minutes old, so a PC that is off or asleep is simply skipped.
param([string]$Distro = 'GoldCandleRender', [string]$Repo = 'kevincaron28/trading-wow', [string]$Gh = 'gh')
$env:WSL_UTF8 = '1'
$alive = Get-CimInstance Win32_Process -Filter "Name='wsl.exe'" | Where-Object { $_.CommandLine -match "-d $Distro" -and $_.CommandLine -match 'sleep infinity' }
if (-not $alive) { Start-Process -WindowStyle Hidden wsl.exe -ArgumentList "-d $Distro --exec /bin/sleep infinity" }
$unit = "actions.runner.$($Repo -replace '/','-').kevin-pc-render.service"
& wsl.exe -d $Distro -u root -- systemctl is-active --quiet $unit
if ($LASTEXITCODE -eq 0) {
  & $Gh variable set GOLDCANDLE_PC_HEARTBEAT -R $Repo --body ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds().ToString()) *> $null
}
