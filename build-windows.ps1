$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw "Command failed: $LASTEXITCODE" } }
if (!(Test-Path '.venv-build\Scripts\python.exe')) { py -3.12 -m venv .venv-build; Check-Exit }
$py = (Resolve-Path '.venv-build\Scripts\python.exe').Path
& $py -m pip install -r requirements-build.txt; Check-Exit
$env:QT_QPA_PLATFORM = 'offscreen'
& $py -m unittest discover -v; Check-Exit
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
& $py -m PyInstaller --noconfirm --clean packaging\Vibe2MC.spec; Check-Exit
$exe = (Resolve-Path 'dist\Vibe2MC\Vibe2MC.exe').Path
$env:QT_QPA_PLATFORM = 'offscreen'
$p = Start-Process -FilePath $exe -ArgumentList '--smoke-test' -PassThru
if (!$p.WaitForExit(30000)) { $p.Kill(); throw 'Frozen app smoke test timed out' }
if ($p.ExitCode -ne 0) { throw "Frozen app smoke test failed: $($p.ExitCode)" }
Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
Copy-Item README.md, README_RU.md, THIRD_PARTY.md, LICENSE, docs\RELEASE.md -Destination dist\Vibe2MC
& $py packaging\collect_notices.py dist\Vibe2MC\licenses; Check-Exit
Copy-Item packaging\GPL-3.txt, packaging\LGPL-3.txt -Destination dist\Vibe2MC\licenses
New-Item -ItemType Directory -Force release | Out-Null
Compress-Archive -Path 'dist\Vibe2MC' -DestinationPath 'release\Vibe2MC-1.0.0-Portable-x64.zip' -Force
$iscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($iscc) { $compiler = $iscc.Source } else { $compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
if (!(Test-Path $compiler)) { throw 'Install Inno Setup 6 before building the installer. Portable ZIP is already built.' }
& $compiler packaging\setup.iss; Check-Exit
Get-ChildItem release -File | Where-Object { $_.Extension -in '.zip','.exe' } | Get-FileHash -Algorithm SHA256 | ForEach-Object { "$($_.Hash.ToLowerInvariant())  $([IO.Path]::GetFileName($_.Path))" } | Set-Content -Encoding ascii release\SHA256SUMS.txt
Get-ChildItem release
