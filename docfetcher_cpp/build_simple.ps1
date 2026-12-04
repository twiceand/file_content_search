# Standalone build for minimal C++ indexer
# This version only uses standard libraries and minimal dependencies

$projectRoot = $PSScriptRoot
$srcDir = Join-Path $projectRoot "src"
$buildDir = Join-Path $projectRoot "build_simple"
$outputDir = Join-Path $buildDir "release"

# Create output directories
New-Item -ItemType Directory -Path $outputDir -Force | Out-Null

# Compile with MinGW or MSVC
$compiler = "cl"  # MSVC
$cxxFlags = @("/std:c++20", "/O2", "/EHsc", "/W4")
$includeDir = $srcDir

Write-Host "Building minimal C++ indexer..." -ForegroundColor Green

# Source files to compile
$sourceFiles = @(
    "text_utils.cpp",
    "main.cpp"
)

$objFiles = @()
foreach ($src in $sourceFiles) {
    $srcPath = Join-Path $srcDir $src
    $objName = [System.IO.Path]::GetFileNameWithoutExtension($src) + ".obj"
    $objPath = Join-Path $outputDir $objName
    
    Write-Host "Compiling $src..."
    & $compiler $cxxFlags /I$includeDir /Fo"$objPath" /c "$srcPath"
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Compilation failed for $src" -ForegroundColor Red
        exit 1
    }
    
    $objFiles += $objPath
}

# Link
Write-Host "Linking executable..." -ForegroundColor Green
$exePath = Join-Path $outputDir "docfetcher_indexer.exe"

& link @objFiles /OUT:$exePath /SUBSYSTEM:CONSOLE

if ($LASTEXITCODE -eq 0) {
    Write-Host "Build successful!" -ForegroundColor Green
    Write-Host "Output: $exePath" -ForegroundColor Cyan
} else {
    Write-Host "Linking failed" -ForegroundColor Red
    exit 1
}
