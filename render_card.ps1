param(
    [Parameter(Mandatory=$true)][string]$SpecPath
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$spec = Get-Content -Raw -Encoding UTF8 $SpecPath | ConvertFrom-Json

function Parse-HexColor([string]$hex) {
    $h = $hex.TrimStart('#')
    $r = [Convert]::ToInt32($h.Substring(0, 2), 16)
    $g = [Convert]::ToInt32($h.Substring(2, 2), 16)
    $b = [Convert]::ToInt32($h.Substring(4, 2), 16)
    return [System.Drawing.Color]::FromArgb(255, $r, $g, $b)
}

function Ensure-ParentDir([string]$filePath) {
    $dir = Split-Path -Parent $filePath
    if ($dir -and -not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}

function Draw-RoundedRect($g, $brush, [float]$x, [float]$y, [float]$w, [float]$h, [float]$r) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $r * 2
    $path.AddArc($x, $y, $d, $d, 180, 90)
    $path.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $path.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
    $path.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $path.CloseFigure()
    $g.FillPath($brush, $path)
    $path.Dispose()
}

function Wrap-Text($g, [string]$text, $font, [float]$maxWidth) {
    $words = $text -split '\s+'
    $lines = New-Object System.Collections.Generic.List[string]
    $current = ""
    $sf = [System.Drawing.StringFormat]::GenericTypographic
    foreach ($w in $words) {
        if ([string]::IsNullOrEmpty($w)) { continue }
        $candidate = if ([string]::IsNullOrEmpty($current)) { $w } else { "$current $w" }
        $size = $g.MeasureString($candidate, $font, 10000, $sf)
        if ($size.Width -gt $maxWidth -and -not [string]::IsNullOrEmpty($current)) {
            $lines.Add($current)
            $current = $w
        } else {
            $current = $candidate
        }
    }
    if (-not [string]::IsNullOrEmpty($current)) {
        $lines.Add($current)
    }
    return $lines
}

function Draw-WrappedLines($g, $lines, $font, $brush, [float]$x, [float]$y, [float]$lineHeight) {
    $sf = [System.Drawing.StringFormat]::GenericTypographic
    $curY = $y
    foreach ($line in $lines) {
        $g.DrawString($line, $font, $brush, $x, $curY, $sf)
        $curY += $lineHeight
    }
    return $curY
}

Ensure-ParentDir $spec.output_path

$width = [int]$spec.width
$height = [int]$spec.height

$bmp = New-Object System.Drawing.Bitmap $width, $height, ([System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAlias
$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality

$bgColor = Parse-HexColor $spec.bg
$g.Clear($bgColor)

if ($spec.mode -eq "profile") {
    $textBrush = New-Object System.Drawing.SolidBrush (Parse-HexColor $spec.text)
    $accentBrush = New-Object System.Drawing.SolidBrush (Parse-HexColor $spec.accent)
    $mutedBrush = New-Object System.Drawing.SolidBrush (Parse-HexColor $spec.muted)

    $sf = [System.Drawing.StringFormat]::GenericTypographic
    $sf.FormatFlags = [System.Drawing.StringFormatFlags]::NoClip

    $lettersFont = New-Object System.Drawing.Font ("Segoe UI", 220, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $subFont = New-Object System.Drawing.Font ("Cascadia Mono", 26, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)

    $lettersSize = $g.MeasureString("mn", $lettersFont, 1000, $sf)
    $dotSize = 42.0
    $gap = 12.0
    $totalW = $lettersSize.Width + $gap + $dotSize

    $startX = ($width - $totalW) / 2.0 - 6.0
    $lettersY = ($height - $lettersSize.Height) / 2.0 - 46.0

    $g.DrawString("mn", $lettersFont, $textBrush, $startX, $lettersY, $sf)
    # Place crisp solid square accent at baseline right of "mn"
    $dotX = $startX + $lettersSize.Width + $gap
    $dotY = $lettersY + $lettersSize.Height - $dotSize - 42.0
    $g.FillRectangle($accentBrush, [float]$dotX, [float]$dotY, [float]$dotSize, [float]$dotSize)

    $subText = "MILDLYNOTABLE"
    $subSize = $g.MeasureString($subText, $subFont, 1000, $sf)
    $subX = ($width - $subSize.Width) / 2.0
    $subY = $lettersY + $lettersSize.Height + 14.0
    $g.DrawString($subText, $subFont, $mutedBrush, $subX, $subY, $sf)

    $lettersFont.Dispose()
    $subFont.Dispose()
    $textBrush.Dispose()
    $accentBrush.Dispose()
    $mutedBrush.Dispose()
}
else {
    $textBrush = New-Object System.Drawing.SolidBrush (Parse-HexColor $spec.text)
    $accentBrush = New-Object System.Drawing.SolidBrush (Parse-HexColor $spec.accent)
    $mutedBrush = New-Object System.Drawing.SolidBrush (Parse-HexColor $spec.muted)
    $pillBgBrush = New-Object System.Drawing.SolidBrush (Parse-HexColor $spec.pill_bg)
    $pillTextBrush = New-Object System.Drawing.SolidBrush (Parse-HexColor $spec.pill_text)
    $rulePen = New-Object System.Drawing.Pen (Parse-HexColor $spec.rule), 2

    $sf = [System.Drawing.StringFormat]::GenericTypographic
    $isReel = ($spec.mode -eq "reel_stage")
    $padX = if ($isReel) { 104.0 } else { 96.0 }
    $contentW = if ($isReel) { $width - $padX - 132.0 } else { $width - (2.0 * $padX) }

    # Top Header
    $topY = if ($isReel) { 210.0 } else { 92.0 }
    $brandFont = New-Object System.Drawing.Font ("Segoe UI", 26, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $monoFont = New-Object System.Drawing.Font ("Cascadia Mono", 20, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $monoRegularFont = New-Object System.Drawing.Font ("Cascadia Mono", 20, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)

    # Square + brand name
    $g.FillRectangle($accentBrush, [float]$padX, [float]($topY + 8), [float]16, [float]16)
    $g.DrawString("mildlynotable", $brandFont, $textBrush, [float]($padX + 28), [float]$topY, $sf)

    # Right meta: category pill + fact number
    $catText = [string]$spec.category
    $numText = [string]$spec.fact_num
    $numSize = $g.MeasureString($numText, $monoRegularFont, 500, $sf)
    $catSize = $g.MeasureString($catText, $monoFont, 500, $sf)

    $pillPadX = 18.0
    $pillPadY = 9.0
    $pillW = $catSize.Width + (2.0 * $pillPadX)
    $pillH = $catSize.Height + (2.0 * $pillPadY)

    $rightEdge = if ($isReel) { $width - 104.0 } else { $width - $padX }
    $numX = $rightEdge - $numSize.Width
    $pillX = $numX - 18.0 - $pillW
    $pillY = $topY - 3.0

    Draw-RoundedRect $g $pillBgBrush $pillX $pillY $pillW $pillH 4.0
    $g.DrawString($catText, $monoFont, $pillTextBrush, [float]($pillX + $pillPadX), [float]($pillY + $pillPadY), $sf)
    $g.DrawString($numText, $monoRegularFont, $mutedBrush, [float]$numX, [float]($topY + 6), $sf)

    $topRuleY = $topY + 74.0
    $g.DrawLine($rulePen, [float]$padX, [float]$topRuleY, [float]$rightEdge, [float]$topRuleY)

    # Bottom Footer
    $bottomRuleY = if ($isReel) { $height - 340.0 } else { $height - 156.0 }
    $g.DrawLine($rulePen, [float]$padX, [float]$bottomRuleY, [float]$rightEdge, [float]$bottomRuleY)

    $footerY = $bottomRuleY + 34.0
    $g.DrawString("USELESS YET RELEVANT", $monoRegularFont, $mutedBrush, [float]$padX, [float]$footerY, $sf)

    $handleText = "@mildlynotable.daily"
    $handleSize = $g.MeasureString($handleText, $monoRegularFont, 500, $sf)
    $blocksW = 30.0
    $handleX = $rightEdge - $blocksW - 16.0 - $handleSize.Width
    $g.DrawString($handleText, $monoRegularFont, $mutedBrush, [float]$handleX, [float]$footerY, $sf)

    # Two tiny minimal geometric blocks on far right
    $bx = $rightEdge - 30.0
    $by = $footerY + 6.0
    $g.FillRectangle($accentBrush, [float]$bx, [float]$by, [float]12, [float]12)
    $mutedBlockBrush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(70, (Parse-HexColor $spec.text)))
    $g.FillRectangle($mutedBlockBrush, [float]($bx + 18), [float]$by, [float]12, [float]12)
    $mutedBlockBrush.Dispose()

    # Center Main Block
    $showFact = if ($null -eq $spec.show_fact) { $true } else { [bool]$spec.show_fact }
    $showNote = if ($null -eq $spec.show_note) { $true } else { [bool]$spec.show_note }

    $factFontSize = [float]$spec.fact_font_size
    $factFont = New-Object System.Drawing.Font ("Segoe UI", $factFontSize, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $noteFont = New-Object System.Drawing.Font ("Segoe UI", 31, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)

    if (-not $showFact) {
        # Stage 1 intro card for Reels
        $hookFont = New-Object System.Drawing.Font ("Segoe UI", 64, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
        $subHookFont = New-Object System.Drawing.Font ("Cascadia Mono", 24, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
        $hookText = [string]$spec.category + " / " + [string]$spec.fact_num
        $hookLines = Wrap-Text $g $hookText $hookFont $contentW
        $hookLineH = 64.0 * 1.15
        $totalH = 8.0 + 36.0 + ($hookLines.Count * $hookLineH) + 28.0 + 30.0
        $startY = $topRuleY + (($bottomRuleY - $topRuleY - $totalH) / 2.0)

        $g.FillRectangle($accentBrush, [float]$padX, [float]$startY, [float]72, [float]8)
        $curY = $startY + 8.0 + 36.0
        $curY = Draw-WrappedLines $g $hookLines $hookFont $textBrush $padX $curY $hookLineH
        $g.DrawString("USELESS YET RELEVANT", $subHookFont, $mutedBrush, [float]$padX, [float]($curY + 20.0), $sf)

        $hookFont.Dispose()
        $subHookFont.Dispose()
    }
    else {
        $factLines = Wrap-Text $g ([string]$spec.fact) $factFont $contentW
        $noteLines = if ([string]::IsNullOrWhiteSpace([string]$spec.note)) { @() } else { Wrap-Text $g ([string]$spec.note) $noteFont ($contentW - 24.0) }

        $factLineH = $factFontSize * 1.18
        $noteLineH = 31.0 * 1.42
        $barH = 8.0
        $gapAfterBar = 38.0
        $gapAfterFact = if ($noteLines.Count -gt 0) { 38.0 } else { 0.0 }

        $totalBlockH = $barH + $gapAfterBar + ($factLines.Count * $factLineH) + $gapAfterFact + ($noteLines.Count * $noteLineH)
        $availTop = $topRuleY
        $availBottom = $bottomRuleY
        $startY = $availTop + (($availBottom - $availTop - $totalBlockH) / 2.0)

        # Accent bar
        $g.FillRectangle($accentBrush, [float]$padX, [float]$startY, [float]72, [float]$barH)
        $curY = $startY + $barH + $gapAfterBar
        $curY = Draw-WrappedLines $g $factLines $factFont $textBrush $padX $curY $factLineH
        if ($showNote -and $noteLines.Count -gt 0) {
            $curY += $gapAfterFact
            [void](Draw-WrappedLines $g $noteLines $noteFont $mutedBrush $padX $curY $noteLineH)
        }
    }

    $brandFont.Dispose()
    $monoFont.Dispose()
    $monoRegularFont.Dispose()
    $factFont.Dispose()
    $noteFont.Dispose()
    $textBrush.Dispose()
    $accentBrush.Dispose()
    $mutedBrush.Dispose()
    $pillBgBrush.Dispose()
    $pillTextBrush.Dispose()
    $rulePen.Dispose()
}

$bmp.Save($spec.output_path, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$bmp.Dispose()
