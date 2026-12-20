param([string]$Project=(Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference='Stop'
$work=Join-Path ([IO.Path]::GetTempPath()) ('triveni-apk-'+[Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
foreach($sourceName in 'AndroidManifest.xml','MainActivity.java','theme.xml'){
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $sourceName) -Destination $work
}
$env:JAVA_HOME='C:\Program Files\Android\Android Studio\jbr'
$env:Path="$env:JAVA_HOME\bin;$env:Path"
$sdk="$env:LOCALAPPDATA\Android\Sdk"
$bt="$sdk\build-tools\35.0.1"
$platform="$sdk\platforms\android-35\android.jar"
function Assert-Tool([string]$Stage){ if($LASTEXITCODE -ne 0){throw "$Stage failed ($LASTEXITCODE)"} }
foreach($dir in 'res\drawable-nodpi','res\values','classes','dex'){New-Item -ItemType Directory -Path (Join-Path $work $dir) -Force | Out-Null}
Copy-Item -LiteralPath "$Project\public\icon-512.png" -Destination "$work\res\drawable-nodpi\triveni.png"
Copy-Item -LiteralPath "$work\theme.xml" -Destination "$work\res\values\theme.xml"
& "$bt\aapt2.exe" compile --dir "$work\res" -o "$work\res.zip"
Assert-Tool 'Resources'
& "$bt\aapt2.exe" link -I $platform --manifest "$work\AndroidManifest.xml" -o "$work\package.apk" "$work\res.zip"
Assert-Tool 'Manifest'
& "$env:JAVA_HOME\bin\javac.exe" -encoding UTF-8 -source 8 -target 8 -bootclasspath "$platform;$bt\core-lambda-stubs.jar" -d "$work\classes" "$work\MainActivity.java"
Assert-Tool 'Java'
& "$env:JAVA_HOME\bin\jar.exe" cf "$work\classes.jar" -C "$work\classes" .
Assert-Tool 'Class archive'
& "$env:JAVA_HOME\bin\java.exe" -cp "$bt\lib\d8.jar" com.android.tools.r8.D8 --release --min-api 24 --lib $platform --output "$work\dex" "$work\classes.jar"
Assert-Tool 'Android bytecode'
& "$env:JAVA_HOME\bin\jar.exe" uf "$work\package.apk" -C "$work\dex" classes.dex
Assert-Tool 'Package'
& "$bt\zipalign.exe" -f 4 "$work\package.apk" "$work\aligned.apk"
Assert-Tool 'Alignment'
$privateDir=Join-Path $Project '.env.android-signing'
$passFile=Join-Path $privateDir 'identity.dpapi'
$keyFile=Join-Path $privateDir 'triveni.p12'
if (!(Test-Path -LiteralPath $passFile) -or !(Test-Path -LiteralPath $keyFile)){throw 'Existing release signing identity is required.'}
Add-Type -AssemblyName System.Security
$keyBytes=[System.Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes($passFile),$null,[System.Security.Cryptography.DataProtectionScope]::CurrentUser)
$env:TRIVENI_APK_SIGNING_PASS=[Convert]::ToBase64String($keyBytes)
try{
    $stagedApk=Join-Path $work 'TRIVENI-AI.apk'
    & "$env:JAVA_HOME\bin\java.exe" -jar "$bt\lib\apksigner.jar" sign --ks $keyFile --ks-key-alias triveni --ks-pass env:TRIVENI_APK_SIGNING_PASS --key-pass env:TRIVENI_APK_SIGNING_PASS --v4-signing-enabled false --out $stagedApk "$work\aligned.apk"
    Assert-Tool 'Signing'
}finally{Remove-Item Env:\TRIVENI_APK_SIGNING_PASS}
& "$env:JAVA_HOME\bin\java.exe" -jar "$bt\lib\apksigner.jar" verify --verbose $stagedApk
Assert-Tool 'Signature verification'
& "$bt\zipalign.exe" -c 4 $stagedApk
Assert-Tool 'Verified alignment'
& "$bt\aapt.exe" dump badging $stagedApk | Select-String -Pattern '^package:','^sdkVersion:','^targetSdkVersion:','^launchable-activity:'
Assert-Tool 'Verified manifest'
$reference = Join-Path $Project 'TRIVENI-AI.apk'
function SignerDigest([string]$file) {
    $lines = & "$env:JAVA_HOME\bin\java.exe" -jar "$bt\lib\apksigner.jar" verify --print-certs $file
    Assert-Tool 'Signer verification'
    $result = @($lines | Select-String '^Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]{64})$')
    if ($result.Count -ne 1) { throw 'Missing reference signer' }
    return $result[0].Matches[0].Groups[1].Value
}
if ((SignerDigest $reference) -ne (SignerDigest $stagedApk)){ throw 'Signing certificate differs from the existing app.' }
$outDir=Join-Path $Project 'release'
New-Item -ItemType Directory -Path $outDir -Force | Out-Null
$outFile=Join-Path $outDir 'TRIVENI-UP-RISE-1.3.apk'
Copy-Item -LiteralPath $stagedApk -Destination $outFile
Get-FileHash -Algorithm SHA256 -LiteralPath $outFile
