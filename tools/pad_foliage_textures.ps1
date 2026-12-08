# Project Vespera — Phase 4.5E Botanical Edge-Padding / Black-Mip-Bleed Eliminator
# Replaces pure-black (R<18 & G<18 & B<18) empty background pixels in PolyHaven foliage diffuse maps
# with rich matched Alpine chlorophyll green so UE5 GPU mipmaps NEVER darken distant trees & grass to grey-black!
Add-Type -AssemblyName System.Drawing

$outDir = "V:\VesperaStudio\Project\VesperaUE5\RawAssets\PhotogrammetryPadded"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$jobs = @(
    @{ Src = "V:\VesperaStudio\Project\VesperaUE5\RawAssets\Photogrammetry\fir_sapling_medium\textures\fir_sapling_medium_twigs_diff_2k.jpg"; Out = "fir_twigs_diff_padded.png"; R = 46; G = 78; B = 28 },
    @{ Src = "V:\VesperaStudio\Project\VesperaUE5\RawAssets\Photogrammetry\island_tree_01\textures\island_tree_01_leaves_diff_2k.jpg";       Out = "broadleaf_leaves_diff_padded.png"; R = 52; G = 86; B = 28 },
    @{ Src = "V:\VesperaStudio\Project\VesperaUE5\RawAssets\Photogrammetry\grass_medium_01\textures\grass_medium_01_diff_2k.jpg";             Out = "grassA_diff_padded.png"; R = 48; G = 82; B = 26 },
    @{ Src = "V:\VesperaStudio\Project\VesperaUE5\RawAssets\Photogrammetry\grass_medium_02\textures\grass_medium_02_diff_2k.jpg";             Out = "grassB_diff_padded.png"; R = 44; G = 76; B = 24 },
    @{ Src = "V:\VesperaStudio\Project\VesperaUE5\RawAssets\Photogrammetry\shrub_02\textures\shrub_02_diff_2k.jpg";                           Out = "shrub_diff_padded.png";  R = 46; G = 78; B = 26 },
    @{ Src = "V:\VesperaStudio\Project\VesperaUE5\RawAssets\Photogrammetry\fern_02\textures\fern_02_diff_2k.jpg";                             Out = "fern_diff_padded.png";   R = 44; G = 84; B = 26 }
)

foreach ($j in $jobs) {
    if (-not (Test-Path $j.Src)) { Write-Host "MISSING: $($j.Src)"; continue }
    $orig = [System.Drawing.Bitmap]::new($j.Src)
    $w = $orig.Width; $h = $orig.Height
    $bmp = [System.Drawing.Bitmap]::new($w, $h, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.DrawImage($orig, 0, 0, $w, $h)
    $g.Dispose(); $orig.Dispose()

    $rect = [System.Drawing.Rectangle]::new(0, 0, $w, $h)
    $data = $bmp.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadWrite, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $byteCount = [Math]::Abs($data.Stride) * $h
    $bytes = New-Object byte[] $byteCount
    [System.Runtime.InteropServices.Marshal]::Copy($data.Scan0, $bytes, 0, $byteCount)

    $fillB = [byte]$j.B; $fillG = [byte]$j.G; $fillR = [byte]$j.R
    $replaced = 0
    $stride = $data.Stride
    for ($y = 0; $y -lt $h; $y++) {
        $row = $y * $stride
        for ($x = 0; $x -lt $w; $x++) {
            $idx = $row + ($x * 3)
            $b = $bytes[$idx]; $gv = $bytes[$idx + 1]; $r = $bytes[$idx + 2]
            if ($r -lt 22 -and $gv -lt 22 -and $b -lt 22) {
                $bytes[$idx]     = $fillB
                $bytes[$idx + 1] = $fillG
                $bytes[$idx + 2] = $fillR
                $replaced++
            }
        }
    }
    [System.Runtime.InteropServices.Marshal]::Copy($bytes, 0, $data.Scan0, $byteCount)
    $bmp.UnlockBits($data)
    $outPath = Join-Path $outDir $j.Out
    $bmp.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    $pct = [Math]::Round(($replaced * 100.0) / ($w * $h), 1)
    Write-Host "[PADDED OK] $($j.Out) | ${w}x${h} | padded ${pct}% black bg -> lush green ($($j.R),$($j.G),$($j.B))"
}
