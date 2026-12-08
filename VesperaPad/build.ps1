$ErrorActionPreference = 'Stop'
$root = 'V:\VesperaPad'
$binDir = "$root\bin"
New-Item -ItemType Directory -Force -Path $binDir | Out-Null
Get-Process -Name 'vespera-pad' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 300

$vcvars = 'V:\VesperaStudio\VS2022\VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path $vcvars)) { throw "VS2022 vcvars64.bat not found at $vcvars" }

Write-Host '=== [1/2] Compiling & Running VesperaPad Protocol Unit Tests ==='
cmd /c "`"$vcvars`" >nul && cl /nologo /std:c++20 /EHsc /O2 /W3 `"$root\host\test_protocol.cpp`" /Fe:`"$binDir\test_protocol.exe`" /Fo:`"$binDir\test_protocol.obj`""
if ($LASTEXITCODE -ne 0) { throw 'test_protocol.cpp compile failed' }
& "$binDir\test_protocol.exe"
if ($LASTEXITCODE -ne 0) { throw 'test_protocol.exe failed' }

Write-Host '=== [2/2] Compiling Native C++20 VesperaPad Host (ViGEmBus + WinRT BLE GATT + 120Hz WS/UDP) ==='
cmd /c "`"$vcvars`" >nul && cl /nologo /std:c++20 /EHsc /O2 /W3 /await:strict `"$root\host\main.cpp`" /Fe:`"$binDir\vespera-pad.exe`" /Fo:`"$binDir\main.obj`" /link setupapi.lib ws2_32.lib user32.lib advapi32.lib crypt32.lib iphlpapi.lib windowsapp.lib"
if ($LASTEXITCODE -ne 0) { throw 'vespera-pad.exe compile failed' }

Write-Host "BUILD COMPLETE: $binDir\vespera-pad.exe"
