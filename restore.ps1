# Restore into an independent database. Never replace the live database.
param([Parameter(Mandatory=$true)][ValidatePattern('^(manual|auto)-[0-9-]+\.dump$')][string]$FileName)
. "$PSScriptRoot/ops/home.ps1"
Wait-IterDocker
if (!(Test-Path -LiteralPath "$privateDir/backups/$FileName" -PathType Leaf)) { throw 'Backup not found.' }
Invoke-IterCompose up -d --wait db
Invoke-IterCompose exec -T db createdb -U postgres -O iter iter_restore
Invoke-IterCompose run --rm --no-deps backups restore $FileName
Invoke-IterCompose exec -T db psql -U iter -d iter_restore -c 'SELECT version_num FROM alembic_version; SELECT count(*) AS matches FROM matches;'
Write-Host 'Restored into iter_restore. The active database has not changed.'
