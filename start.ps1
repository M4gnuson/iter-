param([switch]$Refresh)
. "$PSScriptRoot/ops/home.ps1"
Wait-IterDocker
$url = Get-IterValue 'PUBLIC_URL'
$public = (Get-IterValue 'PRODUCTION') -eq '1'
if ($public -and (Get-IterFunnelUrl) -ne $url) { throw 'Tailscale URL changed. Run setup.ps1 -Funnel.' }
if (!$public -and $url -ne 'http://localhost:8100') { throw 'Run setup.ps1 -Local or -Funnel.' }
Invoke-IterCompose config --quiet
if ($Refresh -or !(& docker image ls --quiet iter-home-app:local)) { Invoke-IterCompose build api }
if ((Get-IterValue 'LLM_PROVIDER') -eq 'ollama') {
    Invoke-IterCompose up -d ollama
    $model = Get-IterValue 'OLLAMA_MODEL'
    $installed = Invoke-IterCompose exec -T ollama ollama list
    if (!($installed -match "^$([regex]::Escape($model))\s")) { Invoke-IterCompose exec -T ollama ollama pull $model }
} else {
    & docker compose --env-file .env.home -f compose.home.yaml --profile ollama stop ollama
    if ($LASTEXITCODE -ne 0) { throw 'Could not check the Ollama service.' }
}
if ($Refresh) { Invoke-IterCompose up -d --force-recreate --no-deps parser }
Invoke-IterCompose up -d --wait --wait-timeout 240
if ($Refresh) { Invoke-IterCompose up -d --force-recreate --no-deps --wait --wait-timeout 120 api }
$ready = Invoke-RestMethod -Uri 'http://127.0.0.1:8100/ready' -TimeoutSec 10
if ($ready.status -ne 'ready') { throw 'Database not ready.' }
if ($public) {
    & tailscale funnel --bg --https=443 http://127.0.0.1:8100
    if ($LASTEXITCODE -ne 0) { throw 'Enable Funnel using the link shown by Tailscale and run start.ps1 again.' }
}
Write-Host "ITER ready: $url"
