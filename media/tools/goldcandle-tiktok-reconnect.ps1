# GoldCandle: reconnect TikTok (adds the inbox-draft permission) with one Authorize click.
# Kevin runs this on his PC. The client key and secret stay in GitHub (environment goldcandle-publish): the
# workflow goldcandle-tiktok-connect.yml hands what is needed back encrypted to a key that exists only in this
# window, and TikTok's answer comes back to this PC through kcaron.top. Nothing is copied by hand, and no key
# value is printed, logged or saved anywhere except GitHub's encrypted secrets.

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo     = 'kevincaron28/Trading-Wow'
$EnvName  = 'goldcandle-publish'
$Workflow = 'goldcandle-tiktok-connect.yml'
$Listen   = 'http://localhost:8766/'
$Redirect = 'https://kcaron.top/goldcandle/'
$Scopes   = 'user.info.basic,video.publish,video.upload'

function Say([string]$text) { Write-Host ''; Write-Host $text -ForegroundColor Yellow }
function Ok([string]$text)  { Write-Host "  $text" -ForegroundColor Green }
function Run-Native([scriptblock]$block) { $ErrorActionPreference = 'Continue'; & $block }

function Save-Secret([string]$name, [string]$value) {
    if ([string]::IsNullOrWhiteSpace($value)) { throw "Nothing to save for $name." }
    Run-Native { gh secret set $name --env $EnvName --repo $Repo --body $value.Trim() *> $null }
    if ($LASTEXITCODE -ne 0) { throw "GitHub did not accept $name." }
    Ok "Saved $name"
}

$rsa = New-Object System.Security.Cryptography.RSACryptoServiceProvider 2048
$pub = $rsa.ExportParameters($false)
$modulus  = [Convert]::ToBase64String($pub.Modulus)
$exponent = [Convert]::ToBase64String($pub.Exponent)

# Runs one step of the GitHub workflow and returns its answer, opened with this window's private key.
function Ask-GitHub([string]$step) {
    $nonce = [guid]::NewGuid().ToString('N').Substring(0, 12)
    Run-Native { gh workflow run $Workflow --repo $Repo --ref main -f step=$step -f nonce=$nonce -f key_modulus=$modulus -f key_exponent=$exponent *> $null }
    if ($LASTEXITCODE -ne 0) { throw "GitHub did not start the $step step." }
    $id = $null
    for ($i = 0; $i -lt 40 -and -not $id; $i++) {
        Start-Sleep -Seconds 3
        $runs = Run-Native { gh run list --repo $Repo --workflow $Workflow --limit 10 --json databaseId,displayTitle } | ConvertFrom-Json
        $hit = $runs | Where-Object { $_.displayTitle -like "*$nonce*" } | Select-Object -First 1
        if ($hit) { $id = $hit.databaseId }
    }
    if (-not $id) { throw "GitHub did not show the $step step." }
    Write-Host "  Waiting for GitHub ($step)..." -ForegroundColor Gray
    Run-Native { gh run watch $id --repo $Repo --exit-status *> $null }
    if ($LASTEXITCODE -ne 0) {
        $why = Run-Native { gh run view $id --repo $Repo --log-failed } | Select-String -Pattern 'TikTok|missing|code' | Select-Object -Last 3
        throw ("GitHub's $step step failed. " + ($why -join ' '))
    }
    $dir = Join-Path $env:TEMP ('gc-tiktok-' + $nonce)
    Run-Native { gh run download $id --repo $Repo -n "tiktok-connect-$nonce" -D $dir *> $null }
    if ($LASTEXITCODE -ne 0) { throw "Could not fetch GitHub's answer ($step)." }
    $sealed = (Get-Content -Path (Join-Path $dir 'answer.txt') -Raw).Trim()
    Remove-Item -Recurse -Force $dir
    $art = Run-Native { gh api "repos/$Repo/actions/runs/$id/artifacts" --jq '.artifacts[0].id' }
    if ($art) { Run-Native { gh api -X DELETE "repos/$Repo/actions/artifacts/$art" *> $null } }
    return [Text.Encoding]::UTF8.GetString($rsa.Decrypt([Convert]::FromBase64String($sealed), $true))
}

$listener = $null
try {
    Write-Host '=== GoldCandle: reconnect TikTok ===' -ForegroundColor Cyan
    if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw 'The GitHub tool is missing. Run goldcandle-connect first.' }
    Run-Native { gh auth status -h github.com *> $null }
    if ($LASTEXITCODE -ne 0) {
        Say 'GitHub sign-in (one time): copy the 8-character code shown below, press Enter, paste it in the browser page, then click Authorize.'
        Run-Native { gh auth login -h github.com -p https -w -s repo }
        if ($LASTEXITCODE -ne 0) { throw 'GitHub sign-in did not finish.' }
    }
    Ok 'GitHub is ready'

    $clientKey = Ask-GitHub 'start'
    Ok 'Got the TikTok app details from GitHub'

    $listener = New-Object System.Net.HttpListener
    $listener.Prefixes.Add($Listen)
    $listener.Start()
    $url = 'https://www.tiktok.com/v2/auth/authorize/?client_key=' + [uri]::EscapeDataString($clientKey) +
        '&scope=' + [uri]::EscapeDataString($Scopes) + '&response_type=code' +
        '&redirect_uri=' + [uri]::EscapeDataString($Redirect) + '&state=gclocal'
    $clientKey = $null
    Say 'Your browser opens TikTok now. Signed in as grix.goldcandle? Click Authorize. That is all.'
    Start-Process $url
    $wait = $listener.BeginGetContext($null, $null)
    if (-not $wait.AsyncWaitHandle.WaitOne([TimeSpan]::FromMinutes(10))) { throw 'No answer from TikTok after 10 minutes. Run this again.' }
    $ctx = $listener.EndGetContext($wait)
    $code = $ctx.Request.QueryString['code']
    $err = $ctx.Request.QueryString['error']
    $msg = if ($code) { 'GoldCandle: TikTok is connected. You can close this tab.' } else { 'GoldCandle: TikTok did not connect. Look at the black window.' }
    $bytes = [Text.Encoding]::UTF8.GetBytes("<html><body style='font-family:sans-serif;padding:40px'><h2>$msg</h2></body></html>")
    $ctx.Response.ContentType = 'text/html; charset=utf-8'
    $ctx.Response.OutputStream.Write($bytes, 0, $bytes.Length)
    $ctx.Response.Close()
    $listener.Stop(); $listener = $null
    if (-not $code) { throw ('TikTok said no (' + $err + '). Run this again and click Authorize.') }
    Ok 'TikTok said yes'

    Save-Secret 'TIKTOK_AUTH_CODE' $code
    $code = $null
    try {
        $refresh = Ask-GitHub 'finish'
        Save-Secret 'TIKTOK_REFRESH_TOKEN' $refresh
        $refresh = $null
    } finally {
        Run-Native { gh secret delete TIKTOK_AUTH_CODE --env $EnvName --repo $Repo *> $null }
    }
    # TikTok hands out a new sign-in each time GoldCandle uses it. The posting jobs save it with a GitHub key that can
    # only change this repository's environment secrets. Ask for that key once, if it isn't saved yet.
    $names = Run-Native { gh secret list --env $EnvName --repo $Repo --json name --jq '.[].name' 2>$null }
    if (-not ($names -contains 'GOLDCANDLE_SECRETS_PAT')) {
        Say 'Last step (one time): a GitHub key so TikTok keeps working after each video. Your browser opens the GitHub page now.'
        Write-Host '  1. Token name: GoldCandle secrets     Expiration: 1 year'
        Write-Host '  2. Repository access: Only select repositories, then pick Trading-Wow'
        Write-Host '  3. Permissions, Repository permissions: Environments = Read and write'
        Write-Host '  4. Click Generate token, then click the copy button next to the new token'
        Start-Process 'https://github.com/settings/personal-access-tokens/new'
        $secure = Read-Host -AsSecureString '  5. Right-click here to paste it (it stays hidden), then press Enter'
        $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
        Save-Secret 'GOLDCANDLE_SECRETS_PAT' $plain
        $plain = $null; $secure = $null
    } else {
        Ok 'GitHub key for TikTok sign-ins is already saved'
    }
    Write-Host ''
    Write-Host 'All done. TikTok is reconnected and stays connected; new GoldCandle videos will land in your TikTok inbox.' -ForegroundColor Cyan
}
catch {
    Write-Host ''
    Write-Host ('Stopped: ' + $_.Exception.Message) -ForegroundColor Red
}
finally {
    if ($listener) { try { $listener.Stop() } catch { } }
    $rsa.Dispose()
}
