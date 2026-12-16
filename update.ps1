. "$PSScriptRoot/ops/home.ps1"
if (git status --porcelain) { throw 'Save your changes before updating.' }
$branch = git branch --show-current
if ($LASTEXITCODE -ne 0 -or !$branch) { throw 'Select a local branch first.' }
git fetch origin $branch
if ($LASTEXITCODE -ne 0) { throw 'Git fetch failed.' }
git merge-base --is-ancestor HEAD FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Local history diverged. Nothing updated.' }
Wait-IterDocker
Invoke-IterCompose stop api
& "$PSScriptRoot/backup.ps1"
git merge --ff-only FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw 'Merge failed. Run start.ps1 to resume.' }
& "$PSScriptRoot/start.ps1" -Refresh
