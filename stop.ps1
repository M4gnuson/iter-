. "$PSScriptRoot/ops/home.ps1"
if ((Get-IterValue 'PRODUCTION') -eq '1') {
    try {
        & tailscale funnel --https=443 off
        if ($LASTEXITCODE -ne 0) { throw 'Funnel still active' }
    } catch { Write-Warning 'Verify tailscale funnel status.' }
}
& docker compose --env-file .env.home -f compose.home.yaml --profile ollama stop
if ($LASTEXITCODE -ne 0) { throw 'Check Docker Desktop.' }
