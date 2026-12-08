# Downloads & restores the single >100 MB Unreal asset (SK_Porsche_911_GT3RS.uasset, 115.7 MB)
# from GitHub Release v1.0.0 into VesperaUE5/Content/Vehicles/Porsche_911_GT3RS/.
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$destDir = Join-Path $repoRoot 'VesperaUE5\Content\Vehicles\Porsche_911_GT3RS'
$destFile = Join-Path $destDir 'SK_Porsche_911_GT3RS.uasset'

if (Test-Path $destFile) {
    Write-Host "[OK] SK_Porsche_911_GT3RS.uasset already exists ($(([math]::Round((Get-Item $destFile).Length / 1MB, 1))) MB)."
    exit 0
}

New-Item -ItemType Directory -Force -Path $destDir | Out-Null
$zipUrl = 'https://github.com/Harshavardhan88/vespera/releases/download/v1.0.0/SK_Porsche_911_GT3RS-uasset.zip'
$tmpZip = Join-Path $env:TEMP 'SK_Porsche_911_GT3RS-uasset.zip'

Write-Host "Downloading SK_Porsche_911_GT3RS-uasset.zip from GitHub Release v1.0.0 ..."
Invoke-WebRequest -Uri $zipUrl -OutFile $tmpZip -UseBasicParsing
Write-Host "Extracting into $destDir ..."
Expand-Archive -Path $tmpZip -DestinationPath $destDir -Force
Remove-Item $tmpZip -Force -ErrorAction SilentlyContinue

if (-not (Test-Path $destFile)) {
    throw "Extraction finished, but $destFile was not found."
}
Write-Host "[DONE] Restored $destFile ($(([math]::Round((Get-Item $destFile).Length / 1MB, 1))) MB)."
