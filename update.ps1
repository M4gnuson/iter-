# A downloaded first-run copy can also run from .git in a 1.0 checkout.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if ((Split-Path -Leaf $PSScriptRoot) -eq '.git') { Set-Location .. }
$root = (Get-Location).Path
. "$root/ops/home.ps1"
function Invoke-GitChecked {
    $result = & git @args
    if ($LASTEXITCODE -ne 0) { throw 'Git failed. No forced update was attempted.' }
    return $result
}
function Test-CleanCheckout {
    if (Invoke-GitChecked status --porcelain) { throw 'Commit or move local edits before updating.' }
}
Test-CleanCheckout
$branch = Invoke-GitChecked branch --show-current
if ($branch -notin 'main','work') { throw 'Use main or the legacy work branch. See WINDOWS.md.' }
Wait-IterDocker
foreach ($file in '.env.home','.iter-private/db_password','.iter-private/db_admin','.iter-private/steam_encryption_key') {
    if (!(Test-Path $file -PathType Leaf) -or !(Get-Item -Force $file).Length) { throw "Restore $file from your private backup first." }
}
$current = (Invoke-IterCompose config --format json | ConvertFrom-Json)
if ($current.name -ne 'iter-home') { throw 'Unexpected Compose project.' }
if ((Get-IterValue 'PRODUCTION') -eq '1' -and (Get-IterFunnelUrl) -ne (Get-IterValue 'PUBLIC_URL')) {
    throw 'Check Tailscale and PUBLIC_URL before updating.'
}
$old = Invoke-GitChecked rev-parse HEAD
Invoke-GitChecked fetch origin main
$new = Invoke-GitChecked rev-parse FETCH_HEAD
Invoke-GitChecked merge-base --is-ancestor HEAD $new
if ($old -eq $new) { Write-Host "Already up to date at $old. To restart run start.ps1."; return }
Write-Host "Updating $branch from $old to origin/main $new"
$stage = Join-Path ([IO.Path]::GetTempPath()) ("iter-" + [guid]::NewGuid().ToString('N'))
$tag = "iter-home-app:candidate-$new"
Invoke-GitChecked worktree add --detach $stage $new
try {
    # Use the existing protected settings. Never copy secrets to the worktree.
    $next = & docker compose --env-file .env.home --project-directory $root -f "$stage/compose.home.yaml" config --format json
    if ($LASTEXITCODE -ne 0) { throw 'New Compose configuration is incompatible.' }
    $next = $next | ConvertFrom-Json
    if ($next.name -ne $current.name -or $next.services.db.image -ne $current.services.db.image -or
        $next.services.api.environment.PUBLIC_URL -ne (Get-IterValue 'PUBLIC_URL') -or
        $next.services.api.environment.PRODUCTION -ne (Get-IterValue 'PRODUCTION')) { throw 'Incompatible server settings.' }
    foreach ($volume in 'pgdata','ipc','inbox') {
        if (!$current.volumes.$volume.name -or $next.volumes.$volume.name -ne $current.volumes.$volume.name) { throw "Volume changed: $volume" }
    }
    & docker build -t $tag $stage
    if ($LASTEXITCODE -ne 0) { throw 'Build failed. The running service has not been stopped.' }
} finally {
    Invoke-GitChecked worktree remove $stage
}
Test-CleanCheckout
if ((Invoke-GitChecked rev-parse HEAD) -ne $old) { throw 'Checkout changed while building.' }
& docker image tag iter-home-app:local "iter-home-app:previous-$old"
if ($LASTEXITCODE -ne 0) { throw 'Could not retain the previous image.' }
$copies = @(Get-ChildItem "$privateDir/backups/manual-*.dump" -File | Select-Object -ExpandProperty Name)
Invoke-IterCompose stop api
try {
    & "$root/backup.ps1"
    $dump = Get-ChildItem "$privateDir/backups/manual-*.dump" -File | Where-Object { $_.Length -gt 0 -and $_.Name -notin $copies } | Select-Object -First 1
    if (!$dump) { throw 'No new verified backup found.' }
    Write-Host "Before update: $old / $($dump.Name)"
    Add-Content -LiteralPath "$privateDir/updates.log" -Encoding ASCII -Value "$old $new $($dump.Name)"
    Invoke-GitChecked merge --ff-only $new
} catch {
    if ((Invoke-GitChecked rev-parse HEAD) -eq $old) { Invoke-IterCompose start api }
    throw
}
try {
    & docker image tag $tag iter-home-app:local
    if ($LASTEXITCODE -ne 0) { throw 'Cannot activate the candidate image.' }
    & "$root/start.ps1"
    foreach ($path in 'health','ready','api/version','') {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8100/$path" -TimeoutSec 10
        if ($r.StatusCode -ne 200 -or (!$path -and $r.Content -notmatch 'id="root"')) { throw "Failed check /$path" }
        if ($path -eq 'api/version') { $version = ($r.Content | ConvertFrom-Json).version }
    }
    Invoke-IterCompose exec -T parser test -S /ipc/replay.sock
    Write-Host "ITER $version is ready. Verified database, app, API and parser. Keep $($dump.Name)."
} catch {
    Write-Warning "Update incomplete. No database rollback attempted. See WINDOWS.md. Previous commit $old, dump $($dump.Name)."
    throw
}
