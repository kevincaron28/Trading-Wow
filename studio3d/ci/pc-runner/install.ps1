# GoldCandle render runner on Kevin's PC: a private GitHub Actions runner (label goldcandle-render) inside
# WSL2 Ubuntu 24.04 stored on D:. Free tools only. Safe to run again: every step skips what is already done.
# See README.md in this folder for what each stage does.
#   prepare : no admin. Copies these scripts to D:\GoldCandleRunner, downloads Ubuntu, puts the
#             "Install GoldCandle render runner" shortcut on the desktop and a logon task that runs "finish".
#   admin   : run from that shortcut (one Windows Yes). Installs WSL and asks for one restart.
#   finish  : no admin, runs by itself at the next logon. Ubuntu on D:, the runner as a service, heartbeat.
#   status  : prints where things stand.
param(
  [ValidateSet('prepare','admin','finish','status')][string]$Stage = 'status',
  [string]$Root = 'D:\GoldCandleRunner',
  [string]$Distro = 'GoldCandleRender',
  [string]$Repo = 'kevincaron28/trading-wow',
  [string]$RunnerName = 'kevin-pc-render',
  [switch]$NoRestartPrompt
)
$ErrorActionPreference = 'Stop'
$env:WSL_UTF8 = '1'
$Scripts = Join-Path $Root 'scripts'
$Log = Join-Path $Root 'install.log'
$UbuntuDir = 'https://cloud-images.ubuntu.com/wsl/releases/24.04/current'
$UbuntuFile = 'ubuntu-noble-wsl-amd64-wsl.rootfs.tar.gz'
function Say([string]$m) { $line = "[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $m; Write-Host $line; New-Item -ItemType Directory -Force $Root | Out-Null; Add-Content -Path $Log -Value $line }
function IsAdmin { ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) }
function WslInstalled { & wsl.exe --version *> $null; return ($LASTEXITCODE -eq 0) }
function DistroExists { if (-not (WslInstalled)) { return $false }; $l = (& wsl.exe -l -q 2>$null) -join "`n"; return ($l -split "`n" | ForEach-Object { $_.Trim() }) -contains $Distro }
function InWsl([string]$user, [string[]]$cmd) { & wsl.exe -d $Distro -u $user -- @cmd; if ($LASTEXITCODE -ne 0) { throw "wsl ($user): $($cmd -join ' ') failed with $LASTEXITCODE" } }
function WslPath([string]$p) { '/mnt/' + $p.Substring(0,1).ToLower() + ($p.Substring(2) -replace '\\','/') }
# Named FindGhExe, not Gh: PowerShell names ignore case, so a function called Gh would find itself instead of gh.exe.
function FindGhExe { $g = Get-Command gh.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1; if ($g) { return $g.Source }; $d = 'C:\Program Files\GitHub CLI\gh.exe'; if (Test-Path $d) { return $d }; throw 'GitHub CLI (gh) not found' }
function Task([string]$name, [string]$vbs, $trigger) {
  $a = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument "`"$vbs`""
  $s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
  Register-ScheduledTask -TaskName $name -Action $a -Trigger $trigger -Settings $s -Force | Out-Null
}
function Hidden([string]$vbs, [string]$ps1, [string]$argline) {
  # A .vbs launcher keeps the PowerShell window hidden, so nothing flashes on screen every few minutes.
  Set-Content -Path $vbs -Encoding ASCII -Value ('CreateObject("WScript.Shell").Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""' + $ps1 + '"" ' + $argline + '", 0, False')
}

switch ($Stage) {
'prepare' {
  New-Item -ItemType Directory -Force $Root, $Scripts | Out-Null
  Copy-Item -Force (Join-Path $PSScriptRoot '*') $Scripts
  $tar = Join-Path $Root $UbuntuFile
  if (-not (Test-Path $tar)) {
    Say "Downloading Ubuntu 24.04 for WSL (official Canonical image)"
    Invoke-WebRequest -UseBasicParsing "$UbuntuDir/$UbuntuFile" -OutFile "$tar.part"
    # Canonical serves SHA256SUMS without a Content-Type, so Windows PowerShell 5.1 returns the body as bytes: decode it.
    $sums = (Invoke-WebRequest -UseBasicParsing "$UbuntuDir/SHA256SUMS").Content
    if ($sums -is [byte[]]) { $sums = [Text.Encoding]::ASCII.GetString($sums) }
    $want = (($sums -split "`n" | ForEach-Object { $_.TrimEnd("`r") } | Where-Object { $_ -match [regex]::Escape($UbuntuFile) + '$' }) | Select-Object -First 1) -replace '\s.*$',''
    $got = (Get-FileHash "$tar.part" -Algorithm SHA256).Hash.ToLower()
    if (-not $want -or $want.Trim().ToLower() -ne $got) { Remove-Item "$tar.part"; throw "Ubuntu image checksum mismatch ($got)" }
    Move-Item "$tar.part" $tar; Say "Ubuntu image verified ($got)"
  }
  $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Install GoldCandle render runner.lnk'
  $sh = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
  $sh.TargetPath = 'powershell.exe'
  $sh.Arguments = "-NoProfile -ExecutionPolicy Bypass -Command `"Start-Process powershell.exe -Verb RunAs -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File \`"$Scripts\install.ps1\`" -Stage admin'`""
  $sh.IconLocation = 'shell32.dll,162'; $sh.Save()
  Hidden (Join-Path $Root 'finish.vbs') "$Scripts\install.ps1" '-Stage finish'
  Task 'GoldCandle runner finish' (Join-Path $Root 'finish.vbs') (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME")
  Say "Prepared. Desktop shortcut and logon task are in place. WSL installed: $(WslInstalled). Admin now: $(IsAdmin)"
}
'admin' {
  if (-not (IsAdmin)) { throw 'Run this stage from the desktop shortcut (it asks Windows for admin).' }
  if ((WslInstalled) -and (DistroExists)) { Say 'WSL and the render Ubuntu are already there; nothing to do here.'; break }
  Say 'Installing WSL (Windows Subsystem for Linux) without a default distro'
  & wsl.exe --install --no-distribution
  Say "wsl --install exit code $LASTEXITCODE"
  if ($LASTEXITCODE -ne 0) {
    Say 'Older wsl.exe: turning on the two Windows features directly'
    & dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart | Out-Null
    & dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart | Out-Null
    Say "dism exit code $LASTEXITCODE (3010 means a restart is needed)"
  }
  # WSL2 also needs the Windows hypervisor to start at boot; some PCs have it set to Off.
  & bcdedit.exe /set hypervisorlaunchtype auto | Out-Null
  Say "bcdedit hypervisorlaunchtype auto: exit code $LASTEXITCODE"
  if ($NoRestartPrompt) { Say 'admin: done; the PC needs one restart, then finish runs at the next sign-in.'; break }
  Write-Host ''
  Write-Host 'WSL is installed. Restart the PC to finish; after you sign in, the render runner sets itself up (no more clicks).'
  $r = Read-Host 'Restart now? Type Y and press Enter (anything else: restart later yourself)'
  if ($r -match '^[Yy]') { shutdown.exe /r /t 15 /c 'Restarting to finish the GoldCandle render runner setup' }
}
'finish' {
  if (-not (WslInstalled)) { & wsl.exe --update *> $null }
  if (-not (WslInstalled)) { Say 'finish: WSL not ready yet; waiting for the admin stage and a restart.'; break }
  New-Item -ItemType Directory -Force (Join-Path $Root 'wsl') | Out-Null
  if (-not (DistroExists)) {
    Say "Importing Ubuntu 24.04 as $Distro on $Root\wsl"
    & wsl.exe --import $Distro (Join-Path $Root 'wsl') (Join-Path $Root $UbuntuFile) --version 2
    if ($LASTEXITCODE -ne 0) { Say "finish: wsl --import failed ($LASTEXITCODE). If it mentions Virtual Machine Platform, the PC still needs its restart."; exit 1 }
  }
  $s = WslPath $Scripts
  Say 'Ubuntu setup (runner user, systemd, packages)'
  InWsl 'root' @('bash', "$s/in-wsl.sh")
  & wsl.exe --terminate $Distro | Out-Null; Start-Sleep 3
  Say 'Registering the GitHub runner (registration token goes straight from gh into config.sh, never printed)'
  $gh = FindGhExe
  & $gh api -X POST "repos/$Repo/actions/runners/registration-token" --jq .token | & wsl.exe -d $Distro -u runner -- bash "$s/configure-runner.sh" $Repo $RunnerName
  if ($LASTEXITCODE -ne 0) { Say "finish: runner registration failed ($LASTEXITCODE)"; exit 1 }
  Hidden (Join-Path $Root 'heartbeat.vbs') "$Scripts\heartbeat.ps1" "-Distro $Distro -Repo $Repo -Gh `"`"$gh`"`""
  $every5 = (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)).Repetition
  $atLogon = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"; $atLogon.Repetition = $every5
  $fromNow = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
  Task 'GoldCandle runner heartbeat' (Join-Path $Root 'heartbeat.vbs') @($atLogon, $fromNow)
  Unregister-ScheduledTask -TaskName 'GoldCandle runner finish' -Confirm:$false -ErrorAction SilentlyContinue
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$Scripts\heartbeat.ps1" -Distro $Distro -Repo $Repo -Gh $gh
  Say 'finish: done. The runner is a service inside WSL and the heartbeat task tells GitHub the PC is on.'
}
'status' {
  Write-Host "WSL installed: $(WslInstalled)   render Ubuntu: $(DistroExists)   admin now: $(IsAdmin)"
  if (DistroExists) { & wsl.exe -d $Distro -u root -- bash -c 'systemctl --no-pager --plain list-units "actions.runner.*" | head -5; nvidia-smi -L 2>/dev/null || echo "no GPU visible in WSL"' }
  Get-ScheduledTask -TaskName 'GoldCandle runner*' -ErrorAction SilentlyContinue | Select-Object TaskName, State | Format-Table -AutoSize
  if (Test-Path $Log) { Get-Content $Log -Tail 15 }
}
}
