$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$distRoot = Join-Path $projectRoot 'dist'
$apkName = 'reditusarcanum-0.1.2-arm64-v8a-release.apk'
$sourceApk = Join-Path $distRoot $apkName
$packageRoot = Join-Path $distRoot 'REDITUS_ARCANUM_Android_Release'
$licenseRoot = Join-Path $packageRoot 'licenses'
$archivePath = Join-Path $distRoot 'REDITUS_ARCANUM_Android_Release.zip'

if (-not (Test-Path -LiteralPath $sourceApk -PathType Leaf)) {
    throw "APK not found: $sourceApk"
}

New-Item -ItemType Directory -Path $licenseRoot -Force | Out-Null
Get-ChildItem -LiteralPath $packageRoot -File -Filter 'reditusarcanum-*.apk' |
    Where-Object { $_.Name -ne $apkName } |
    ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force }
Copy-Item -LiteralPath $sourceApk -Destination (Join-Path $packageRoot $apkName) -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'DISTRIBUTION_README.md') -Destination (Join-Path $packageRoot 'README.md') -Force
Copy-Item -LiteralPath (Join-Path $projectRoot 'BGM\README.md') -Destination (Join-Path $licenseRoot 'BGM_CREDITS.md') -Force
Copy-Item -LiteralPath (Join-Path $projectRoot 'fonts\README.md') -Destination (Join-Path $licenseRoot 'FONT_CREDITS.md') -Force
foreach ($name in @('Cinzel-OFL.txt', 'Hahmlet-OFL.txt', 'SUIT-OFL.txt')) {
    Copy-Item -LiteralPath (Join-Path $projectRoot "fonts\$name") -Destination (Join-Path $licenseRoot $name) -Force
}

$hash = (Get-FileHash -LiteralPath (Join-Path $packageRoot $apkName) -Algorithm SHA256).Hash
Set-Content -LiteralPath (Join-Path $packageRoot 'SHA256.txt') -Value "$hash  $apkName" -Encoding utf8

if (Test-Path -LiteralPath $archivePath) {
    Remove-Item -LiteralPath $archivePath -Force
}
Compress-Archive -LiteralPath $packageRoot -DestinationPath $archivePath -CompressionLevel Optimal
Write-Output "Distribution folder: $packageRoot"
Write-Output "Distribution ZIP: $archivePath"
