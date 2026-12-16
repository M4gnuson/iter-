param([switch]$Refresh)
. "$PSScriptRoot/ops/home.ps1"
Wait-IterDocker
$url = Get-IterValue 'PUBLIC_URL'
$public = (Get-IterValue 'PRODUCTION') -eq '1'
if ($public -and (Get-IterFunnelUrl) -ne $url) { throw 'Tailscale URL changed. Run setup.ps1 -Funnel.' }
if (!$public -and $url -ne 'http://localhost:8100') { throw 'Run setup.ps1 -Local or -Funnel.' }
$spec = (Invoke-IterCompose config --format json | ConvertFrom-Json)
if ($spec.services.api.environment.PUBLIC_URL -ne $url -or $spec.services.api.environment.PRODUCTION -ne (Get-IterValue 'PRODUCTION')) {
    throw 'Remove PUBLIC_URL and PRODUCTION overrides from the shell before starting ITER.'
}
if ($Refresh -or !(& docker image ls --quiet iter-home-app:local)) { Invoke-IterCompose build api }
if ((Get-IterValue 'LLM_PROVIDER') -eq 'ollama') {
    Invoke-IterCompose up -d ollama
    $model = Get-IterValue 'OLLAMA_MODEL'
    for ($i=0; $i -lt 30; $i++) {
        try {
            $installed = Invoke-IterCompose exec -T ollama ollama list
            break
        } catch {
            if ($i -eq 29) { throw }
            Start-Sleep -Seconds 2
        }
    }
    if (!($installed -match "^$([regex]::Escape($model))\s")) { Invoke-IterCompose exec -T ollama ollama pull $model }
} else {
    & docker compose --env-file .env.home -f compose.home.yaml --profile ollama stop ollama
    if ($LASTEXITCODE -ne 0) { throw 'Could not check the Ollama service.' }
}
Invoke-IterCompose up -d --wait --wait-timeout 240 db parser
if ($Refresh) {
    Invoke-IterCompose up -d --force-recreate --no-deps --wait --wait-timeout 150 api
} else {
    Invoke-IterCompose up -d --no-deps --wait --wait-timeout 150 api
}
Invoke-IterCompose up -d --no-deps backups
$ready = Invoke-RestMethod -Uri 'http://127.0.0.1:8100/ready' -TimeoutSec 10
if ($ready.status -ne 'ready') { throw 'Database not ready.' }
if ($public) {
    & tailscale funnel --bg --https=443 http://127.0.0.1:8100
    if ($LASTEXITCODE -ne 0) { throw 'Enable Funnel using the link shown by Tailscale and run start.ps1 again.' }
}
Write-Host "ITER ready: $url"
