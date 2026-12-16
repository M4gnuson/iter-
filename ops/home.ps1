$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$script:settingsFile = Join-Path (Get-Location) '.env.home'
$script:privateDir = Join-Path (Get-Location) '.iter-private'
function Get-IterValue([string]$Name) {
    $line = Get-Content -LiteralPath $settingsFile | Where-Object { $_.StartsWith("$Name=") } | Select-Object -Last 1
    if ($line) { return $line.Substring($Name.Length + 1).Trim() }
    return ''
}
function Invoke-IterCompose {
    if (!(Test-Path $settingsFile)) { throw 'Run setup.ps1 first.' }
    $options = @('compose','--env-file','.env.home','-f','compose.home.yaml')
    if ((Get-IterValue 'LLM_PROVIDER') -eq 'ollama') { $options += @('--profile','ollama') }
    & docker @options @args
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed. Check Docker Desktop and the message above.' }
}
function Wait-IterDocker {
    if (!(Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install Docker Desktop with WSL 2 first.' }
    for ($i=0; $i -lt 60; $i++) {
        try {
            $os = & docker info --format '{{.OSType}}' 2>$null
            if ($LASTEXITCODE -eq 0 -and $os -eq 'linux') { return }
        } catch { <# Windows PowerShell may throw on native stderr during boot. #> }
        if ($i -eq 0 -and $env:OS -eq 'Windows_NT') {
            $desktop = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
            if (Test-Path $desktop) { Start-Process -FilePath $desktop }
        }
        Start-Sleep -Seconds 4
    }
    throw 'Docker Linux engine did not start.'
}
function Get-IterFunnelUrl {
    $status = (& tailscale status --json | ConvertFrom-Json)
    if ($LASTEXITCODE -ne 0 -or $status.BackendState -ne 'Running') { throw 'Sign in to Tailscale.' }
    $domain = $status.Self.DNSName.TrimEnd('.')
    if ($domain -notmatch '^[a-z0-9.-]+\.ts\.net$') { throw 'Enable MagicDNS and HTTPS in Tailscale.' }
    return "https://$domain"
}
