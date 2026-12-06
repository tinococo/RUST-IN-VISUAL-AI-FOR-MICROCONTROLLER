# Compila el firmware con ESP-IDF v5.5.4 (PowerShell).
#
#   .\herramientas\compilar.ps1 -Variante espnn  -Build D:\ruta\corta\b-espnn
#   .\herramientas\compilar.ps1 -Variante ansi_c -Build D:\ruta\corta\b-ansi
#
# Requiere las variables de entorno NY_ESP_TFLITE_MICRO_DIR (esp-tflite-micro en
# 131773e6) y NY_ESP_NN_DIR (esp-nn en 9f16d67, v1.6.0). Las rutas de los
# modelos se pueden sobrescribir con NY_MODELO_MCUNET_IN0,
# NY_MODELO_MICRONETS_VWW2 y NY_MODELO_PERSON_DETECT (véase main/CMakeLists.txt).
# Se recomienda un directorio de build corto, fuera del repositorio.
param(
    [ValidateSet("espnn", "ansi_c")] [string] $Variante = "espnn",
    [Parameter(Mandatory = $true)] [string] $Build,
    [string] $PerfilIdf = "C:\Espressif\tools\Microsoft.v5.5.4.PowerShell_profile.ps1"
)
$ErrorActionPreference = "Stop"
foreach ($v in "NY_ESP_TFLITE_MICRO_DIR", "NY_ESP_NN_DIR") {
    if (-not (Test-Path env:$v)) { throw "Falta la variable de entorno $v" }
}
. $PerfilIdf *> $null
$proyecto = Split-Path -Parent $PSScriptRoot
$build = $Build -replace '\\', '/'
$defaults = if ($Variante -eq "ansi_c") { "sdkconfig.defaults;sdkconfig.defaults.ansi_c" } else { "sdkconfig.defaults" }
Push-Location $proyecto
try {
    idf.py -B $build -D "SDKCONFIG=$build/sdkconfig" -D "SDKCONFIG_DEFAULTS=$defaults" set-target esp32s3
    if ($LASTEXITCODE -ne 0) { throw "set-target falló ($LASTEXITCODE)" }
    idf.py -B $build -D "SDKCONFIG=$build/sdkconfig" -D "SDKCONFIG_DEFAULTS=$defaults" build
    if ($LASTEXITCODE -ne 0) { throw "build falló ($LASTEXITCODE)" }
} finally {
    Pop-Location
}
