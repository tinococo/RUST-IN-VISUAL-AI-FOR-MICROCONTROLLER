# Compila el firmware ESP-IDF de NEUROYAMS LAB (TFLM + ESP-NN y núcleo Rust).
#
#   .\herramientas\compilar.ps1 -Build D:\ruta\corta\b-idf
#
# 1. Compila el núcleo Rust (nucleo-ffi) como biblioteca estática con el toolchain `esp`.
# 2. Compila el proyecto con ESP-IDF v5.5.4 y enlaza esa biblioteca.
#
# Dependencias (las mismas que firmware/tflm-esp-nn-arena de 1chan, PR #68):
#   NY_ESP_TFLITE_MICRO_DIR  esp-tflite-micro en 131773e66a9860ae88a32bde952676af4615f338
#   NY_ESP_NN_DIR            esp-nn en 9f16d67ff3fd238976f39904f8afcd8f6a1f43f6 (v1.6.0)
# Si no están definidas, se usan los clones completos con los que compiló 1chan,
# <NEUROYAMS-LAB>\tmp-mcu\esp-tflite-micro y \esp-nn (upstream\esp-tflite-micro no trae
# third_party/), y se comprueba que estén en esos commits. Los modelos: ver main/CMakeLists.txt.
param(
    [Parameter(Mandatory = $true)] [string] $Build,
    [string] $PerfilIdf = "C:\Espressif\tools\Microsoft.v5.5.4.PowerShell_profile.ps1"
)
$ErrorActionPreference = "Stop"
$proyecto = Split-Path -Parent $PSScriptRoot
$lab = (Resolve-Path (Join-Path $proyecto "..\..\..\..")).Path
$esperados = @{
    "NY_ESP_TFLITE_MICRO_DIR" = @("tmp-mcu\esp-tflite-micro", "131773e66a9860ae88a32bde952676af4615f338")
    "NY_ESP_NN_DIR"           = @("tmp-mcu\esp-nn", "9f16d67ff3fd238976f39904f8afcd8f6a1f43f6")
}
foreach ($v in $esperados.Keys) {
    if (-not (Test-Path "env:$v")) { Set-Item "env:$v" (Join-Path $lab $esperados[$v][0]) }
    $dir = (Get-Item "env:$v").Value
    $commit = (git -C $dir rev-parse HEAD).Trim()
    if ($commit -ne $esperados[$v][1]) { throw "$v ($dir) está en $commit, se esperaba $($esperados[$v][1])" }
    Write-Host "$v = $dir ($commit)"
}

# 1. Núcleo Rust.
Push-Location (Join-Path $proyecto "nucleo-ffi")
try {
    cargo +esp build --release
    if ($LASTEXITCODE -ne 0) { throw "cargo build falló ($LASTEXITCODE)" }
} finally { Pop-Location }
$env:NY_NUCLEO_LIB = Join-Path $proyecto "nucleo-ffi\target\xtensa-esp32s3-none-elf\release\libneuroyams_lab_idf_ffi.a"

# 2. ESP-IDF.
# El perfil de ESP-IDF emite errores no terminantes; con "Stop" abortarían este script.
$ErrorActionPreference = "Continue"
. $PerfilIdf *> $null
$ErrorActionPreference = "Stop"
if (-not $env:IDF_PATH) { throw "No se cargó ESP-IDF desde $PerfilIdf" }
$build = $Build.Replace([char]92, [char]47)  # barras invertidas -> '/'
Push-Location $proyecto
try {
    if (-not (Test-Path (Join-Path $Build "sdkconfig"))) {
        idf.py -B $build -D "SDKCONFIG=$build/sdkconfig" set-target esp32s3
        if ($LASTEXITCODE -ne 0) { throw "set-target falló ($LASTEXITCODE)" }
    }
    idf.py -B $build -D "SDKCONFIG=$build/sdkconfig" build
    if ($LASTEXITCODE -ne 0) { throw "build falló ($LASTEXITCODE)" }
} finally { Pop-Location }
