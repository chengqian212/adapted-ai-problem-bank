param(
    [Parameter(Mandatory=$true)][string]$ChineseSource,
    [Parameter(Mandatory=$true)][string]$EnglishSource
)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$deliveryRoot=Split-Path -Parent $PSScriptRoot
$figureRoot=Join-Path $deliveryRoot 'palmer_penguins_task\fig'
New-Item -ItemType Directory -Path $figureRoot -Force | Out-Null
$results=@()
foreach ($entry in @(
    @{Language='zh';Source=$ChineseSource;Name='cover_zh_1920x1080.png'},
    @{Language='en';Source=$EnglishSource;Name='cover_en_1920x1080.png'}
)) {
    $sourcePath=(Resolve-Path -LiteralPath $entry.Source).Path
    $targetPath=[IO.Path]::GetFullPath((Join-Path $figureRoot $entry.Name))
    if (Test-Path -LiteralPath $targetPath) { throw "Refusing to overwrite an existing cover: $targetPath" }
    $sourceImage=[Drawing.Image]::FromFile($sourcePath)
    $bitmap=[Drawing.Bitmap]::new(1920,1080,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $bitmap.SetResolution(96,96)
    $graphics=[Drawing.Graphics]::FromImage($bitmap)
    try {
        $graphics.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $graphics.CompositingQuality=[Drawing.Drawing2D.CompositingQuality]::HighQuality
        $graphics.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        # Export normalization only: uniform scaling and centered aspect correction.
        # All creative artwork and localized typography come from image_gen.
        $scale=[Math]::Max(1920.0/$sourceImage.Width,1080.0/$sourceImage.Height)
        $cropWidth=1920.0/$scale
        $cropHeight=1080.0/$scale
        $cropX=($sourceImage.Width-$cropWidth)/2
        $cropY=($sourceImage.Height-$cropHeight)/2
        $sourceRectangle=[Drawing.RectangleF]::new($cropX,$cropY,$cropWidth,$cropHeight)
        $destinationRectangle=[Drawing.RectangleF]::new(0,0,1920,1080)
        $graphics.DrawImage($sourceImage,$destinationRectangle,$sourceRectangle,[Drawing.GraphicsUnit]::Pixel)
        $bitmap.Save($targetPath,[Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $graphics.Dispose()
        $bitmap.Dispose()
        $sourceImage.Dispose()
    }
    $check=[Drawing.Image]::FromFile($targetPath)
    try { if ($check.Width -ne 1920 -or $check.Height -ne 1080) { throw 'Wrong cover dimensions.' } }
    finally { $check.Dispose() }
    $length=(Get-Item -LiteralPath $targetPath).Length
    if ($length -gt 5MB) { throw 'Cover exceeds the SOP 5 MB limit.' }
    $results += [PSCustomObject]@{
        language=$entry.Language; file=$entry.Name; width=1920; height=1080; aspect_ratio='16:9'
        bytes=$length; sha256=(Get-FileHash -LiteralPath $targetPath -Algorithm SHA256).Hash.ToLowerInvariant()
        source_sha256=(Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
        rendering='Built-in image_gen; localized text; deterministic System.Drawing export normalization only'
    }
}
$results | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $figureRoot 'cover_validation.json') -Encoding utf8
$results | Select-Object language,file,width,height,bytes
