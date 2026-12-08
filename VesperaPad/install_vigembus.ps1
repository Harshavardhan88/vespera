$ErrorActionPreference = 'Stop'
$url = 'https://github.com/nefarius/ViGEmBus/releases/download/v1.22.0/ViGEmBus_1.22.0_x64_x86_arm64.exe'
$out = 'V:\VesperaPad\bin\ViGEmBus_1.22.0_x64_x86_arm64.exe'
New-Item -ItemType Directory -Force -Path 'V:\VesperaPad\bin' | Out-Null

Write-Host "Downloading official Nefarius ViGEmBus 1.22.0 driver -> $out ..."
Invoke-WebRequest -Uri $url -OutFile $out -UseBasicParsing
Write-Host "Launching ViGEmBus installer (accept UAC prompt, takes ~10 seconds)..."
Start-Process -FilePath $out -Wait
Write-Host "Done! Restart start_vespera_pad.ps1 to activate True Analog Xbox 360 XInput."
