[CmdletBinding()]
param([switch]$Funnel,[switch]$Local,[switch]$AutoStart,[switch]$NoAutoStart,
      [switch]$Keys,[switch]$SteamGC,[switch]$DisableGC,[switch]$PrepareOnly,
      [ValidateSet('groq','ollama')][string]$Provider)
. "$PSScriptRoot/ops/home.ps1"
function Set-IterValue([string]$Name,[string]$Value) {
    $lines = @(Get-Content $settingsFile | Where-Object { !$_.StartsWith("$Name=") })
    Set-Content -LiteralPath $settingsFile -Value ($lines + "$Name=$Value") -Encoding ASCII
}
function New-IterSecret([string]$Name) {
    $file = Join-Path $privateDir $Name
    if (Test-Path $file) {
        if ((Get-Item $file).Length -eq 0) { throw "Empty secret $Name. Restore it from backup." }
        return
    }
    if (!$first) { throw "Missing $Name. Restore .iter-private from backup before continuing." }
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    [IO.File]::WriteAllText($file,[BitConverter]::ToString($bytes).Replace('-',''))
}
function Read-IterSecret([string]$Name) {
    $value = Read-Host "$Name (Enter to keep current)" -AsSecureString
    if ($value.Length) {
        $plain = [Net.NetworkCredential]::new('', $value).Password
        [IO.File]::WriteAllText((Join-Path $privateDir $Name),$plain.Trim())
    }
}
if ($Funnel -and $Local) { throw 'Select either -Local or -Funnel.' }
$first = !(Test-Path $settingsFile)
New-Item -ItemType Directory -Force -Path $privateDir | Out-Null
if ($env:OS -eq 'Windows_NT') {
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    & icacls $privateDir /inheritance:r /grant:r "*${sid}:(OI)(CI)F" '*S-1-5-18:(OI)(CI)F' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Could not protect the secrets directory. Use a local NTFS disk.' }
}
New-Item -ItemType Directory -Force -Path "$privateDir/backups" | Out-Null
foreach ($name in 'db_admin','db_password','steam_encryption_key') { New-IterSecret $name }
if ($first) { Copy-Item .env.example $settingsFile }
foreach ($name in 'groq_api_key','steam_api_key','gc_refresh_token') {
    $file = Join-Path $privateDir $name
    if (!(Test-Path $file)) { [IO.File]::WriteAllText($file,'') }
}
if ($Provider) { Set-IterValue 'LLM_PROVIDER' $Provider }
if ($Keys) { Read-IterSecret 'groq_api_key'; Read-IterSecret 'steam_api_key' }
if ($SteamGC) {
    $id = Read-Host 'SteamID64 of the separate CS2 service account'
    if ($id -notmatch '^[0-9]{17}$') { throw 'Invalid SteamID64' }
    Read-IterSecret 'gc_refresh_token'
    foreach ($name in 'steam_api_key','gc_refresh_token') {
        if (!(Get-Item "$privateDir/$name").Length) { throw "Missing $name" }
    }
    Set-IterValue 'GC_STEAM_ID' $id
    Set-IterValue 'SERVER_REPLAYS' '1'
}
if ($DisableGC) {
    Set-IterValue 'SERVER_REPLAYS' '0'
    [IO.File]::WriteAllText("$privateDir/gc_refresh_token",'')
}
if ($Funnel) {
    Set-IterValue 'PUBLIC_URL' (Get-IterFunnelUrl)
    Set-IterValue 'PRODUCTION' '1'
}
if ($Local) {
    if ((Get-IterValue 'PRODUCTION') -eq '1') {
        & tailscale funnel --https=443 off
        if ($LASTEXITCODE -ne 0) { throw 'Disable the ITER Funnel before switching to local mode.' }
    }
    Set-IterValue 'PUBLIC_URL' 'http://localhost:8100'
    Set-IterValue 'PRODUCTION' '0'
}
if ($AutoStart -or $NoAutoStart) {
    $folder = [Environment]::GetFolderPath('Startup')
    $shortcut = Join-Path $folder 'ITER.lnk'
    if ($AutoStart) {
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
        $link.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
        $link.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\start.ps1`""
        $link.WorkingDirectory = $PSScriptRoot
        $link.WindowStyle = 7
        $link.Save()
    } elseif (Test-Path $shortcut) { Remove-Item -LiteralPath $shortcut }
}
if (!$PrepareOnly) { & "$PSScriptRoot/start.ps1" -Refresh }
