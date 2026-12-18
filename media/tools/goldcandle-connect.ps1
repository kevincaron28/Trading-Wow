# GoldCandle: connect YouTube and TikTok for one-click private posting.
# Kevin runs this himself on his PC (see goldcandle-connect.bat). It reads the keys on this PC only and saves
# them straight into GitHub's encrypted environment secrets for kevincaron28/Trading-Wow (environment
# goldcandle-publish). It never prints, logs or saves a key value anywhere else.
# Nothing is posted by this script. Posting still needs Kevin's approval on each episode (media/PUBLISHING_SETUP.md).

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo           = 'kevincaron28/Trading-Wow'
$EnvName        = 'goldcandle-publish'
$GoogleRedirect = 'http://localhost:8765/'
$TikTokRedirect = 'https://kcaron.top/goldcandle/'

function Say([string]$text) { Write-Host ''; Write-Host $text -ForegroundColor Yellow }
function Ok([string]$text)  { Write-Host "  $text" -ForegroundColor Green }

# Windows PowerShell turns a program's error text into a stop when errors are set to Stop, even when the
# program only reports "not signed in". Run outside programs (gh, winget) with errors set to Continue and
# go by their exit code instead.
function Run-Native([scriptblock]$block) {
    $ErrorActionPreference = 'Continue'
    & $block
}

function Save-Secret([string]$name, [string]$value) {
    if ([string]::IsNullOrWhiteSpace($value)) { throw "Nothing to save for $name." }
    Run-Native { gh secret set $name --env $EnvName --repo $Repo --body $value.Trim() *> $null }
    if ($LASTEXITCODE -ne 0) { throw "GitHub did not accept $name." }
    Ok "Saved $name"
}

# Waits until the clipboard holds something new that passes the test, then empties the clipboard.
function Wait-Clipboard([scriptblock]$test) {
    Set-Clipboard -Value ' '
    while ($true) {
        Start-Sleep -Milliseconds 400
        $v = Get-Clipboard -Raw
        if ($v -and $v.Trim() -and (& $test $v.Trim())) { Set-Clipboard -Value ' '; return $v.Trim() }
    }
}

try {
    Write-Host '=== GoldCandle: connect YouTube and TikTok ===' -ForegroundColor Cyan

    # --- GitHub tool -------------------------------------------------------------------------------
    if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
        Say 'Installing the GitHub tool (one time). If Windows asks, say Yes.'
        Run-Native { winget install --id GitHub.cli -e }
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
        if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw 'The GitHub tool did not install. Close this window and run the file again.' }
    }
    Run-Native { gh auth status -h github.com *> $null }
    if ($LASTEXITCODE -ne 0) {
        Say 'GitHub sign-in (one time): copy the 8-character code shown below, press Enter, paste the code in the browser page, then click Authorize.'
        Run-Native { gh auth login -h github.com -p https -w -s repo }
        if ($LASTEXITCODE -ne 0) { throw 'GitHub sign-in did not finish.' }
    }
    Ok 'GitHub is ready'

    # --- YouTube -----------------------------------------------------------------------------------
    # Skip YouTube when an earlier run already saved its keys (names only are listed, never values).
    $saved = Run-Native { gh secret list --env $EnvName --repo $Repo 2>$null }
    $youtubeDone = ($saved | Out-String) -match 'YOUTUBE_REFRESH_TOKEN'
    if ($youtubeDone) { Ok 'YouTube was already connected, skipping it' }
    if (-not $youtubeDone) {
    $downloads = $null
    try { $downloads = (New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path } catch { }
    if (-not $downloads) { $downloads = Join-Path $env:USERPROFILE 'Downloads' }
    $keyFile = Get-ChildItem -Path $downloads -Filter 'client_secret_*.json' -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $keyFile) {
        throw 'I could not find the Google key file in Downloads. On the Google Cloud page, click Download JSON, then run this file again.'
    }
    $cfg = Get-Content -Path $keyFile.FullName -Raw | ConvertFrom-Json
    $client = if ($cfg.web) { $cfg.web } else { $cfg.installed }
    $gid = $client.client_id
    $gsecret = $client.client_secret
    if (-not $gid -or -not $gsecret) { throw 'The Google key file looks incomplete. Download it again from Google Cloud.' }

    Say 'YouTube: your browser opens now. Pick your Google account, then the GoldCandle Market News channel. If Google says the app is not verified, click Advanced, then Go to GoldCandle Publisher, then Continue / Allow.'
    $state = [guid]::NewGuid().ToString('N')
    $listener = New-Object System.Net.HttpListener
    $listener.Prefixes.Add($GoogleRedirect)
    $listener.Start()
    $authUrl = 'https://accounts.google.com/o/oauth2/v2/auth' +
        '?client_id=' + [uri]::EscapeDataString($gid) +
        '&redirect_uri=' + [uri]::EscapeDataString($GoogleRedirect) +
        '&response_type=code' +
        '&scope=' + [uri]::EscapeDataString('https://www.googleapis.com/auth/youtube.upload') +
        '&access_type=offline&prompt=consent&state=' + $state
    Start-Process $authUrl
    $code = $null
    try {
        while (-not $code) {
            $ctx = $listener.GetContext()
            $q = $ctx.Request.QueryString
            $page = 'Waiting for Google...'
            if ($q['error']) { $page = 'Google sign-in was cancelled. You can close this tab.' }
            elseif ($q['code'] -and $q['state'] -eq $state) { $code = $q['code']; $page = 'YouTube is connected. You can close this tab and go back to the black window.' }
            $bytes = [Text.Encoding]::UTF8.GetBytes("<html><body style='font-family:sans-serif;font-size:22px'>$page</body></html>")
            $ctx.Response.ContentType = 'text/html; charset=utf-8'
            $ctx.Response.OutputStream.Write($bytes, 0, $bytes.Length)
            $ctx.Response.Close()
            if ($q['error']) { throw 'Google sign-in was cancelled.' }
        }
    } finally { $listener.Stop() }

    $tok = Invoke-RestMethod -Method Post -Uri 'https://oauth2.googleapis.com/token' -Body @{
        code = $code; client_id = $gid; client_secret = $gsecret; redirect_uri = $GoogleRedirect; grant_type = 'authorization_code'
    }
    if (-not $tok.refresh_token) { throw 'Google did not give a long-term key. Run this file again.' }
    Save-Secret 'YOUTUBE_CLIENT_ID' $gid
    Save-Secret 'YOUTUBE_CLIENT_SECRET' $gsecret
    Save-Secret 'YOUTUBE_REFRESH_TOKEN' $tok.refresh_token
    $gsecret = $null; $tok = $null
    }

    # --- TikTok ------------------------------------------------------------------------------------
    Say 'TikTok: in Chrome, go to the TikTok for Developers tab. Under Credentials, click the copy button next to Client key (either one first is fine).'
    $first = Wait-Clipboard { param($v) $v -notmatch '\s' -and $v.Length -ge 8 -and $v.Length -le 64 }
    Ok 'Got the first one'
    Say 'Now click the copy button next to the other one (Client secret).'
    $second = Wait-Clipboard { param($v) $v -notmatch '\s' -and $v.Length -ge 8 -and $v.Length -le 64 -and $v -ne $first }
    Ok 'Got the second one'
    # The Client key is the shorter of the two, so the order they were copied in does not matter.
    if ($first.Length -le $second.Length) { $tkey = $first; $tsecret = $second } else { $tkey = $second; $tsecret = $first }
    $first = $null; $second = $null

    Say 'Your browser opens TikTok now. Make sure you are signed in as the GoldCandle account (grix.goldcandle) and click Authorize. When the kcaron.top page opens, click its address bar and press Ctrl+C.'
    $ttUrl = 'https://www.tiktok.com/v2/auth/authorize/' +
        '?client_key=' + [uri]::EscapeDataString($tkey) +
        '&scope=user.info.basic,video.publish,video.upload&response_type=code' +
        '&redirect_uri=' + [uri]::EscapeDataString($TikTokRedirect) + '&state=gc'
    Start-Process $ttUrl
    $back = Wait-Clipboard { param($v) $v -match '[?&]code=' }
    $m = [regex]::Match($back, '[?&]code=([^&#\s]+)')
    $ttCode = [uri]::UnescapeDataString($m.Groups[1].Value)
    $back = $null

    $tt = Invoke-RestMethod -Method Post -Uri 'https://open.tiktokapis.com/v2/oauth/token/' `
        -ContentType 'application/x-www-form-urlencoded' -Body @{
            client_key = $tkey; client_secret = $tsecret; code = $ttCode; grant_type = 'authorization_code'; redirect_uri = $TikTokRedirect
        }
    $ttRefresh = if ($tt.refresh_token) { $tt.refresh_token } elseif ($tt.data -and $tt.data.refresh_token) { $tt.data.refresh_token } else { $null }
    if (-not $ttRefresh) { throw ('TikTok did not give a key (' + $tt.error + ' ' + $tt.error_description + '). Run this file again.') }
    Save-Secret 'TIKTOK_CLIENT_KEY' $tkey
    Save-Secret 'TIKTOK_CLIENT_SECRET' $tsecret
    Save-Secret 'TIKTOK_REFRESH_TOKEN' $ttRefresh
    $tsecret = $null; $tt = $null; $ttRefresh = $null

    Write-Host ''
    Write-Host 'All done. YouTube and TikTok are connected. Nothing was posted.' -ForegroundColor Cyan
    if ($keyFile) { Write-Host 'You can delete the Google key file from Downloads now:' $keyFile.Name }
}
catch {
    Write-Host ''
    Write-Host ('Stopped: ' + $_.Exception.Message) -ForegroundColor Red
}
finally {
    try { Set-Clipboard -Value ' ' } catch { }
}
