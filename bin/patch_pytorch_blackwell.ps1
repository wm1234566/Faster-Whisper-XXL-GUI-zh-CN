#Requires -Version 5.1
<#
.SYNOPSIS
    Patch bundled PyTorch compiled binaries for Blackwell GPU (RTX 50 series) support.
.DESCRIPTION
    RTX 5070 (Blackwell) is not supported by PyTorch 2.2.2's compiled CUDA kernels.
    This replaces only compiled binaries (_C.pyd, CUDA DLLs, torch_*.dll) from
    PyTorch 2.7.0+cu128 while keeping the Python source files from the original.
.NOTES
    Requires: torch-2.7.0+cu128-cp310-cp310-win_amd64.whl in project root.
    Run this with the GUI closed. Backup is created automatically.
#>

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BaseDir = Resolve-Path "$ScriptDir\.."
$XxlData = "$BaseDir\bin\_xxl_data"
$BackupDir = "$BaseDir\bin\_xxl_data_torch_backup"
$LocalWheel = "$BaseDir\torch-2.7.0+cu128-cp310-cp310-win_amd64.whl"

Add-Type -AssemblyName System.IO.Compression.FileSystem

function Write-Step    { param([string]$M) Write-Host ">>> $M" -ForegroundColor Cyan }
function Write-Error   { param([string]$M) Write-Host ">>> ERROR: $M" -ForegroundColor Red }
function Write-Success { param([string]$M) Write-Host ">>> $M" -ForegroundColor Green }

# ----------------------------------------------------------------
# Step 1: Check prerequisites
# ----------------------------------------------------------------
Write-Step "Checking prerequisites..."

if (-not (Test-Path "$XxlData\torch")) {
    Write-Error "Cannot find $XxlData\torch. Run from project root."
    exit 1
}

# ----------------------------------------------------------------
# Step 2: Create backup
# ----------------------------------------------------------------
Write-Step "Creating backup of current torch directory..."
if (Test-Path $BackupDir) { Remove-Item -Recurse -Force $BackupDir }
Copy-Item -Recurse "$XxlData\torch" $BackupDir -Force
Write-Success "Backup saved to: $BackupDir"

# ----------------------------------------------------------------
# Step 3: Extract new binaries from wheel
# ----------------------------------------------------------------
Write-Step "Extracting PyTorch 2.7.0+cu128 binaries from wheel..."
$ExtractDir = "$env:TEMP\torch_extracted"
if (Test-Path $ExtractDir) { Remove-Item -Recurse -Force $ExtractDir }
[System.IO.Compression.ZipFile]::ExtractToDirectory($LocalWheel, $ExtractDir)
$NewTorch = "$ExtractDir\torch"
if (-not (Test-Path $NewTorch)) {
    Write-Error "Extraction failed."
    exit 1
}

# ----------------------------------------------------------------
# Step 4: Replace compiled binaries only
# ----------------------------------------------------------------
Write-Step "Replacing compiled binaries..."

# _C.cp310-win_amd64.pyd (CUDA kernel extension)
Copy-Item -LiteralPath "$NewTorch\_C.cp310-win_amd64.pyd" -Destination "$XxlData\torch\_C.cp310-win_amd64.pyd" -Force
Write-Success "  Replaced: torch\_C.cp310-win_amd64.pyd"

# All .dll files in torch/lib
Get-ChildItem -LiteralPath "$NewTorch\lib" -Filter "*.dll" | ForEach-Object {
    $dst = "$XxlData\torch\lib\$($_.Name)"
    Copy-Item -LiteralPath $_.FullName -Destination $dst -Force
    Write-Success "  Replaced: torch\lib\$($_.Name)"
}

# Also copy .lib files (some are needed for loading)
Get-ChildItem -LiteralPath "$NewTorch\lib" -Filter "*.lib" | ForEach-Object {
    $dst = "$XxlData\torch\lib\$($_.Name)"
    Copy-Item -LiteralPath $_.FullName -Destination $dst -Force
    Write-Success "  Replaced: torch\lib\$($_.Name)"
}

# ----------------------------------------------------------------
# Step 5: Update version.py to note the patch
# ----------------------------------------------------------------
Write-Step "Updating version.py..."
$VersionPy = Get-Content -Path "$XxlData\torch\version.py" -Raw
$VersionPy -replace "__version__ = '.*'", "__version__ = '2.2.2+cu121-patched-cu128'" | Set-Content -Path "$XxlData\torch\version.py" -Force -Encoding UTF8
Write-Success "  Updated: torch\version.py"

# ----------------------------------------------------------------
# Step 6: Update torchvision CUDA DLLs
# ----------------------------------------------------------------
$TvDir = "$XxlData\torchvision"
if (Test-Path $TvDir) {
    Write-Step "Updating torchvision CUDA DLLs..."
    $NewTvCuda = Get-ChildItem -LiteralPath "$NewTorch\..\torchvision" -Filter "cudart64*.dll" -ErrorAction SilentlyContinue
    $NewTvNvjpeg = Get-ChildItem -LiteralPath "$NewTorch\..\torchvision" -Filter "nvjpeg64*.dll" -ErrorAction SilentlyContinue
    foreach ($f in $NewTvCuda) {
        Copy-Item -LiteralPath $f.FullName -Destination "$TvDir\cudart64_12.dll" -Force
        Write-Success "  Replaced: torchvision\cudart64_12.dll"
    }
    foreach ($f in $NewTvNvjpeg) {
        Copy-Item -LiteralPath $f.FullName -Destination "$TvDir\nvjpeg64_12.dll" -Force
        Write-Success "  Replaced: torchvision\nvjpeg64_12.dll"
    }
}

# ----------------------------------------------------------------
# Step 7: Cleanup
# ----------------------------------------------------------------
Write-Step "Cleaning up..."
Remove-Item -Recurse -Force $ExtractDir -ErrorAction SilentlyContinue

Write-Step "========================================="
Write-Success "Patch complete! Blackwell CUDA kernels deployed."
Write-Step "========================================="
Write-Step ""
Write-Step "Backup of old torch at: $BackupDir"
Write-Step ""
Write-Step "To restore:"
Write-Step "  Remove-Item -Recurse -Force \"$XxlData\torch\""
Write-Step "  Copy-Item -Recurse \"$BackupDir\" \"$XxlData\torch\""
Write-Step ""
Write-Step "Now restart Faster-Whisper-XXL-GUI and try again."