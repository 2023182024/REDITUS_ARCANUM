param([switch]$Console)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $pythonPath)) {
    python -m venv (Join-Path $projectRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw '가상 환경 생성 실패' }
}

& $pythonPath -m pip install -r (Join-Path $projectRoot 'prototype\requirements.txt') 'pyinstaller>=6.15,<7'
if ($LASTEXITCODE -ne 0) { throw '빌드 의존성 설치 실패' }

$arguments = @(
    '--noconfirm', '--clean', '--onedir',
    '--name', 'REDITUS_ARCANUM',
    '--paths', (Join-Path $projectRoot 'prototype'),
    '--collect-all', 'pico2d',
    '--collect-all', 'sdl2dll',
    '--add-data', "$(Join-Path $projectRoot 'images');images",
    '--add-data', "$(Join-Path $projectRoot 'fonts');fonts",
    '--add-data', "$(Join-Path $projectRoot 'BGM');BGM",
    '--add-data', "$(Join-Path $projectRoot 'soundeffects');soundeffects",
    '--distpath', (Join-Path $projectRoot 'dist'),
    '--workpath', (Join-Path $projectRoot 'build\windows'),
    '--specpath', (Join-Path $projectRoot 'build\windows'),
    (Join-Path $projectRoot 'prototype\main.py')
)
if (-not $Console) { $arguments = @('--windowed') + $arguments }

Push-Location $projectRoot
try {
    & $pythonPath -m PyInstaller @arguments
    if ($LASTEXITCODE -ne 0) { throw 'Windows 실행 파일 빌드 실패' }
} finally {
    Pop-Location
}

Write-Output (Join-Path $projectRoot 'dist\REDITUS_ARCANUM\REDITUS_ARCANUM.exe')
