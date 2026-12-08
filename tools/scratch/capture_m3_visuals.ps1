$ErrorActionPreference = "Stop"
$ubt = "V:\VesperaStudio\UE_5.5\Engine\Build\BatchFiles\Build.bat"
$ueExe = "V:\VesperaStudio\UE_5.5\Engine\Binaries\Win64\UnrealEditor.exe"
$uproj = "V:\VesperaStudio\Project\VesperaUE5\VesperaUE5.uproject"
$map   = "/Game/Maps/L_VesperaGP_Circuit"
$shotDir = "V:\VesperaStudio\Project\VesperaUE5\Saved\Screenshots\WindowsEditor"
$outDir  = "C:\Users\harsh\.gemini\antigravity\brain\d9d4f042-a1eb-4900-b2d8-aed99f647b4e"

Write-Host "=== [1] INCREMENTAL COMPILE (AutoShot & PerfLog hooks) ==="
& $ubt VesperaUE5Editor Win64 Development "-Project=$uproj" -WaitMutex -NoHotReloadFromIDE
if ($LASTEXITCODE -ne 0) { throw "UBT failed with $LASTEXITCODE" }

function Capture-UE5Shot {
    param(
        [string]$Name,
        [string[]]$ExtraArgs
    )
    Write-Host "=== Capturing DX12 GPU Screenshot: $Name ==="
    if (Test-Path $shotDir) { Get-ChildItem $shotDir -Filter "*.png" | Remove-Item -Force -ErrorAction SilentlyContinue }
    $argList = @("`"$uproj`"", $map, "-game", "-ResX=1920", "-ResY=1080", "-windowed", "-NoSplash", "-nosound", "-AutoShot", "-AutoShotDelay=5.0") + $ExtraArgs
    $proc = Start-Process -FilePath $ueExe -ArgumentList $argList -PassThru
    $peakVram = 0
    $deadline = (Get-Date).AddSeconds(90)
    while (-not $proc.HasExited) {
        Start-Sleep -Seconds 2
        $vRaw = (& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits).Trim()
        $vInt = 0
        if ([int]::TryParse($vRaw, [ref]$vInt) -and $vInt -gt $peakVram) { $peakVram = $vInt }
        if ((Get-Date) -gt $deadline) {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            throw "Timed out waiting for $Name"
        }
    }
    $png = Get-ChildItem $shotDir -Filter "*.png" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $png) { throw "No screenshot PNG produced for $Name in $shotDir!" }
    $dest = Join-Path $outDir "$Name.png"
    Copy-Item $png.FullName $dest -Force
    Write-Host "  [OK] $Name.png ($($png.Length) bytes) | Peak Dedicated VRAM: $peakVram MiB"
    Start-Sleep -Seconds 2
}

Capture-UE5Shot -Name "m3_dry_pitstraight_6cup" -ExtraArgs @("-NoMenu")
Capture-UE5Shot -Name "m3_turn1_alpine_clean"   -ExtraArgs @("-NoMenu", "-SpawnAtM=480")
Capture-UE5Shot -Name "m3_pitbay0_dyno_porsche" -ExtraArgs @("-Garage")
Capture-UE5Shot -Name "m3_night_floodlit"       -ExtraArgs @("-NoMenu", "-Night")
Capture-UE5Shot -Name "m3_wet_storm_3drain"     -ExtraArgs @("-NoMenu", "-Wet")
Write-Host "=== ALL 5 M3 DX12 GPU SCREENSHOTS VERIFIED & COPIED ==="
