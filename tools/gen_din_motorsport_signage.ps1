# Project Vespera — Phase 4.5 Broadcast DIN 1451 (Bahnschrift) Motorsport Signage Generator
# Replaces 8-bit pixel text with razor-sharp anti-aliased German DIN vector typography, rivets & grime!
Add-Type -AssemblyName System.Drawing

$outDir = "V:\VesperaStudio\Project\VesperaUE5\RawAssets\PBR_Phase4\Generated"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

function Make-BrakeBoard([string]$numStr, [string]$outFile) {
    $w = 1024; $h = 1024
    $bmp = New-Object System.Drawing.Bitmap($w, $h)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit

    # Subtle off-white weathered aluminum sign plate gradient
    $bgBrush = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
        (New-Object System.Drawing.Point(0, 0)),
        (New-Object System.Drawing.Point(0, $h)),
        [System.Drawing.Color]::FromArgb(255, 240, 242, 244),
        [System.Drawing.Color]::FromArgb(255, 212, 215, 219)
    )
    $g.FillRectangle($bgBrush, 0, 0, $w, $h)

    # FIA Crimson top & bottom safety header bars + fine dark inner frame
    $redBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 198, 20, 26))
    $darkBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 18, 20, 24))
    $g.FillRectangle($redBrush, 0, 0, $w, 96)
    $g.FillRectangle($redBrush, 0, $h - 96, $w, 96)
    $framePen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 28, 30, 34), 16)
    $g.DrawRectangle($framePen, 28, 122, $w - 56, $h - 244)

    # Authentic German Bahnschrift SemiBold Condensed / Bold DIN typography
    $fontSize = if ($numStr.Length -eq 3) { 355 } else { 420 }
    $fontNum = New-Object System.Drawing.Font("Bahnschrift", $fontSize, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $fontSub = New-Object System.Drawing.Font("Bahnschrift", 64, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center

    $g.DrawString($numStr, $fontNum, $darkBrush, (New-Object System.Drawing.RectangleF(0, 140, $w, 600)), $sf)
    $g.DrawString("METRES", $fontSub, $redBrush, (New-Object System.Drawing.RectangleF(0, 720, $w, 110)), $sf)

    # Subtle metallic mounting bolt heads in all 4 corners
    $boltBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 130, 136, 144))
    $boltRim = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 50, 54, 60), 4)
    $w2 = $w - 82; $h2 = $h - 176
    foreach ($pt in @(@(58, 152), @($w2, 152), @(58, $h2), @($w2, $h2))) {
        $g.FillEllipse($boltBrush, [int]$pt[0], [int]$pt[1], 24, 24)
        $g.DrawEllipse($boltRim, [int]$pt[0], [int]$pt[1], 24, 24)
    }

    # Lower-edge road-dust grime gradient
    $grime = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
        (New-Object System.Drawing.Point(0, 740)),
        (New-Object System.Drawing.Point(0, $h)),
        [System.Drawing.Color]::FromArgb(0, 38, 34, 28),
        [System.Drawing.Color]::FromArgb(72, 38, 34, 28)
    )
    $g.FillRectangle($grime, 0, 740, $w, $h - 740)

    $bmp.Save($outFile, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Write-Output "  [DIN PNG OK] $outFile"
}

function Make-SponsorBanner([string]$outFile) {
    $w = 2048; $h = 512
    $bmp = New-Object System.Drawing.Bitmap($w, $h)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit

    # Deep anodized graphite metallic gradient backdrop
    $bg = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
        (New-Object System.Drawing.Point(0, 0)),
        (New-Object System.Drawing.Point(0, $h)),
        [System.Drawing.Color]::FromArgb(255, 16, 19, 24),
        [System.Drawing.Color]::FromArgb(255, 28, 32, 40)
    )
    $g.FillRectangle($bg, 0, 0, $w, $h)

    # Subtle diagonal motorsport carbon sheen lines
    $linePen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(22, 255, 255, 255), 3)
    for ($x = -512; $x -lt $w + 512; $x += 28) {
        $g.DrawLine($linePen, $x, 0, $x + 512, 512)
    }

    # Sleek FIA crimson & champagne gold racing accents
    $redBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 208, 22, 28))
    $goldBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 232, 186, 56))
    $whiteBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 242, 244, 248))
    $mutedBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 178, 184, 194))

    $g.FillRectangle($redBrush, 0, 0, $w, 24)
    $g.FillRectangle($redBrush, 0, $h - 24, $w, 24)
    $g.FillRectangle($goldBrush, 0, 24, $w, 6)

    # Angled Swiss-style motorsport speed chevrons on left & right ends
    $polyL = [System.Drawing.Point[]]@(
        (New-Object System.Drawing.Point(44, 96)), (New-Object System.Drawing.Point(132, 96)),
        (New-Object System.Drawing.Point(86, 416)), (New-Object System.Drawing.Point(20, 416))
    )
    $g.FillPolygon($redBrush, $polyL)
    $r1 = $w - 132; $r2 = $w - 44; $r3 = $w - 20; $r4 = $w - 86
    $polyR = [System.Drawing.Point[]]@(
        (New-Object System.Drawing.Point($r1, 96)), (New-Object System.Drawing.Point($r2, 96)),
        (New-Object System.Drawing.Point($r3, 416)), (New-Object System.Drawing.Point($r4, 416))
    )
    $g.FillPolygon($redBrush, $polyR)

    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center

    $fMain = New-Object System.Drawing.Font("Bahnschrift", 148, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $fSub  = New-Object System.Drawing.Font("Bahnschrift", 54, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)

    $g.DrawString("VESPERA  GRAND  PRIX", $fMain, $whiteBrush, (New-Object System.Drawing.RectangleF(0, 68, $w, 250)), $sf)
    $g.DrawString("FIA  GRADE  1  CIRCUIT   |   4.572 KM   |   DRS  DETECTION", $fSub, $mutedBrush, (New-Object System.Drawing.RectangleF(0, 318, $w, 110)), $sf)

    $bmp.Save($outFile, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Write-Output "  [DIN PNG OK] $outFile"
}

Make-BrakeBoard "150" (Join-Path $outDir "T_BrakeBoard_150.png")
Make-BrakeBoard "100" (Join-Path $outDir "T_BrakeBoard_100.png")
Make-BrakeBoard "50"  (Join-Path $outDir "T_BrakeBoard_50.png")
Make-SponsorBanner    (Join-Path $outDir "T_SponsorBanner_Vespera.png")
Write-Output "[VESPERA PHASE 4.5] CRISP GERMAN DIN 1451 MOTORSPORT SIGNAGE GENERATED!"
