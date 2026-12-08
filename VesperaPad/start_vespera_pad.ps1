$ErrorActionPreference = 'Stop'
$root = 'V:\VesperaPad'
$exe = "$root\bin\vespera-pad.exe"
$certDir = "$root\certs"
$pfxPath = "$certDir\vesperapad.pfx"

if (-not (Test-Path $exe)) {
    & "$root\build.ps1"
}

# Generate a local LAN self-signed TLS cert once so iOS Safari & Android Chrome allow Gyroscope + WebBluetooth!
New-Item -ItemType Directory -Force -Path $certDir | Out-Null
$lanIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and $_.PrefixOrigin -ne 'WellKnown' } | Select-Object -First 1 -ExpandProperty IPAddress)
if (-not $lanIp) { $lanIp = '127.0.0.1' }

if (-not (Test-Path $pfxPath)) {
    Write-Host "Generating local HTTPS certificate for $lanIp (unlocks iOS/Android Gyroscope & WebBluetooth)..."
    $cert = New-SelfSignedCertificate `
        -Subject "CN=VesperaPad" `
        -TextExtension @("2.5.29.17={text}IPAddress=$lanIp&IPAddress=127.0.0.1&DNS=localhost") `
        -CertStoreLocation "Cert:\CurrentUser\My" `
        -KeyExportPolicy Exportable `
        -NotAfter (Get-Date).AddYears(3)
    $pwd = ConvertTo-SecureString -String 'vesperapad' -Force -AsPlainText
    Export-PfxCertificate -Cert $cert -FilePath $pfxPath -Password $pwd | Out-Null
}

Write-Host "===================================================================="
Write-Host "  OPEN ON IPHONE / ANDROID (GYRO + BLUETOOTH ENABLED):"
Write-Host "  -->  https://${lanIp}:4748   (Accept self-signed warning once)"
Write-Host "  Fallback HTTP (touch only): http://${lanIp}:4747"
Write-Host "===================================================================="

$proxyProc = Start-Process -FilePath 'node' `
    -ArgumentList "`"$root\host\https_proxy.mjs`" `"$pfxPath`" 4748 4747 vesperapad" `
    -NoNewWindow -PassThru

try {
    & $exe --web-root "$root\web" --port 4747
} finally {
    if ($proxyProc -and -not $proxyProc.HasExited) {
        Stop-Process -Id $proxyProc.Id -Force -ErrorAction SilentlyContinue
    }
}
