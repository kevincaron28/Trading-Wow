# GoldCandle: save the Buffer API key to GitHub (environment goldcandle-publish) without showing it.
# Kevin runs this on his PC after making the key in Buffer (Settings, then API). The key is read hidden, sent to
# gh on stdin and never printed or saved anywhere else.
$ErrorActionPreference = 'Stop'
$secure = Read-Host -AsSecureString 'Right-click here to paste the Buffer key (it stays hidden), then press Enter'
$plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
if ([string]::IsNullOrWhiteSpace($plain)) { Write-Host 'Nothing was pasted; nothing saved.' -ForegroundColor Red; exit 1 }
$plain.Trim() | gh secret set BUFFER_API_KEY --env goldcandle-publish --repo kevincaron28/Trading-Wow
$ok = $LASTEXITCODE
$plain = $null; $secure = $null
if ($ok -eq 0) { Write-Host 'Saved the Buffer key to GitHub. You can close this window.' -ForegroundColor Green }
else { Write-Host 'GitHub did not accept the key. Run this again.' -ForegroundColor Red; exit 1 }
