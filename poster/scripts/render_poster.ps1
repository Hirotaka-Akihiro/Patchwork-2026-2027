# Renders the canonical HTML poster into Print PDF and 300 DPI Master PNG.
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$posterDir = Split-Path -Parent $scriptDir
$htmlPath = "file:///$($posterDir.Replace('\', '/'))/index.html"
$pdfPath = Join-Path $posterDir "FYPPoster-F26-008-Patchwork.pdf"
$pngPath = Join-Path $posterDir "FYPPoster-F26-008-Patchwork-300DPI.png"
$chromePath = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$tempDir = Join-Path $env:TEMP "chrome_poster_render"

Write-Host "1. Rendering 22.5'' x 34.5'' Vector Print PDF..." -ForegroundColor Cyan
Start-Process -FilePath $chromePath -ArgumentList "--headless=new","--disable-gpu","--user-data-dir=`"$tempDir`"","--print-to-pdf=`"$pdfPath`"","--no-pdf-header-footer",$htmlPath -Wait

Write-Host "2. Rendering 300 DPI Master PNG (6750 x 10350 px @ 300 DPI)..." -ForegroundColor Cyan
Start-Process -FilePath $chromePath -ArgumentList "--headless=new","--disable-gpu","--user-data-dir=`"$tempDir`"","--window-size=1620,2484","--force-device-scale-factor=4.1666667","--screenshot=`"$pngPath`"",$htmlPath -Wait
& python -c "
from PIL import Image
im = Image.open(r'$pngPath').convert('RGB')
im.save(r'$pngPath', dpi=(300, 300))
print(f'Master PNG: {im.size} @ 300 DPI')
"

Write-Host "Done! Master outputs updated in $posterDir" -ForegroundColor Green
