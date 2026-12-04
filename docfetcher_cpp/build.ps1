# Build script for DocFetcher C++ project

$vcpkgRoot = "C:\vcpkg"
$projectRoot = $PSScriptRoot
$buildDir = Join-Path $projectRoot "build"

# Check if vcpkg is available
if (-not (Test-Path $vcpkgRoot)) {
    Write-Host "Error: vcpkg not found at $vcpkgRoot" -ForegroundColor Red
    exit 1
}

# Create build directory
if (Test-Path $buildDir) {
    Remove-Item $buildDir -Recurse -Force
}
New-Item -ItemType Directory -Path $buildDir -Force | Out-Null

# Install dependencies
Write-Host "Installing dependencies..." -ForegroundColor Green
Push-Location $vcpkgRoot
.\vcpkg install sqlite3:x64-windows zlib:x64-windows pugixml:x64-windows nlohmann-json:x64-windows
Pop-Location

# Configure with CMake
Write-Host "Configuring CMake..." -ForegroundColor Green
Push-Location $buildDir
cmake -G Ninja `
    -DCMAKE_BUILD_TYPE=Release `
    -DCMAKE_TOOLCHAIN_FILE="$vcpkgRoot\scripts\buildsystems\vcpkg.cmake" `
    -DVCPKG_TARGET_TRIPLET=x64-windows `
    -DVCPKG_HOST_TRIPLET=x64-windows `
    ..

if ($LASTEXITCODE -ne 0) {
    Write-Host "CMake configuration failed" -ForegroundColor Red
    Pop-Location
    exit 1
}

# Build
Write-Host "Building project..." -ForegroundColor Green
cmake --build . --config Release

if ($LASTEXITCODE -eq 0) {
    Write-Host "Build completed successfully!" -ForegroundColor Green
    Write-Host "Output: $buildDir\Release\docfetcher_indexer.exe" -ForegroundColor Cyan
} else {
    Write-Host "Build failed" -ForegroundColor Red
}

Pop-Location
