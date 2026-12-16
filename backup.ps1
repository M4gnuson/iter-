. "$PSScriptRoot/ops/home.ps1"
Wait-IterDocker
Invoke-IterCompose up -d --wait db
Invoke-IterCompose run --rm --no-deps backups manual
Write-Host "Keep an encrypted offline copy of $privateDir and .env.home"
