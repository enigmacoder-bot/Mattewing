# Run from a Windows x64 developer machine with uv and PowerShell 7.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Set-Location (Split-Path $PSScriptRoot)
$work = Join-Path $env:TEMP ("Mattewing-build-" + [guid]::NewGuid())
$app = Join-Path $work 'Mattewing'
$python = Join-Path $app 'runtime\python.exe'
New-Item -ItemType Directory -Path "$app\models" -Force | Out-Null
uv python install 3.12.12 --install-dir "$work\base" --no-bin --no-registry
$base = Join-Path $work 'base\cpython-3.12.12-windows-x86_64-none'
Copy-Item $base "$app\runtime" -Recurse
if (-not (Test-Path $python)) { throw "Standalone CPython runtime missing" }
uv pip install --link-mode copy --python $python --break-system-packages --no-deps --index-url https://download.pytorch.org/whl/cpu torch==2.14.1+cpu
uv pip install --link-mode copy --python $python --break-system-packages --no-deps -r requirements.txt
uv pip check --python $python
& $python -B -m unittest -v test_engine
$url = 'https://huggingface.co/PramaLLC/BEN3/resolve/65375e59851e9ce58ca5033bfa44f4ff75aa00d5/ben3.pth'
Invoke-WebRequest $url -OutFile "$app\models\ben3.pth"
& $python -B scripts/package.py $app
Write-Output "Build directory $work"
