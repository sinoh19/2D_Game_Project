$ErrorActionPreference = 'Stop'
# Run from a Visual Studio x64 Developer PowerShell. No SDL development headers needed.
$nativeDirectory = $PSScriptRoot
$buildDirectory = Join-Path ([System.IO.Path]::GetTempPath()) ('smooth-music-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $buildDirectory | Out-Null
Push-Location $buildDirectory
try {
    & cl /nologo /LD /O2 /MT /W4 (Join-Path $nativeDirectory 'smooth_music.c') /Fe:(Join-Path $nativeDirectory 'smooth_music_win64.dll') /link /IMPLIB:(Join-Path $buildDirectory 'smooth_music.lib')
    if ($LASTEXITCODE -ne 0) { throw 'Native music mixer build failed' }
} finally {
    Pop-Location
}
