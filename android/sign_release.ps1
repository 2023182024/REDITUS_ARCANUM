param(
    [string]$UnsignedApk = 'dist/reditusarcanum-0.1.2-arm64-v8a-release-unsigned.apk'
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$sourceApk = (Resolve-Path -LiteralPath (Join-Path $projectRoot $UnsignedApk)).Path
$signingRoot = Join-Path $projectRoot '.android-signing'
$keyFile = Join-Path $signingRoot 'release.keystore'
$passwordFile = Join-Path $signingRoot 'password.dpapi'
$toolsRoot = Join-Path $projectRoot '.android-tools/build-tools-r36/android-16'
$zipalign = Join-Path $toolsRoot 'zipalign.exe'
$apksigner = Join-Path $toolsRoot 'apksigner.bat'
$alignedApk = Join-Path $projectRoot 'dist/reditusarcanum-0.1.2-arm64-v8a-release-aligned.apk'
$releaseApk = Join-Path $projectRoot 'dist/reditusarcanum-0.1.2-arm64-v8a-release.apk'

foreach ($required in @($keyFile, $passwordFile, $zipalign, $apksigner)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Required signing file not found: $required"
    }
}

$secure = Get-Content -LiteralPath $passwordFile -TotalCount 1 | ConvertTo-SecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
$previousJavaHome = $env:JAVA_HOME
try {
    $env:REDITUS_APK_SIGN_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    $env:JAVA_HOME = Split-Path (Split-Path (Get-Command keytool).Source -Parent) -Parent

    & $zipalign -f 4 $sourceApk $alignedApk
    if ($LASTEXITCODE -ne 0) { throw 'zipalign failed' }

    & $apksigner sign --ks $keyFile --ks-type PKCS12 --ks-key-alias reditus-release `
        --ks-pass env:REDITUS_APK_SIGN_PASSWORD --key-pass env:REDITUS_APK_SIGN_PASSWORD `
        --out $releaseApk $alignedApk
    if ($LASTEXITCODE -ne 0) { throw 'apksigner failed' }

    & $apksigner verify --verbose --print-certs $releaseApk
    if ($LASTEXITCODE -ne 0) { throw 'APK signature verification failed' }
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    Remove-Item Env:REDITUS_APK_SIGN_PASSWORD -ErrorAction SilentlyContinue
    $env:JAVA_HOME = $previousJavaHome
}

Write-Output "Signed release APK: $releaseApk"
