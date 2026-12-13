# Compila el firmware con ESP-IDF v5.5.4 (PowerShell).
#
#   .\herramientas\compilar.ps1 -Variante espnn  -Build D:\ruta\corta\b-espnn
#   .\herramientas\compilar.ps1 -Variante ansi_c -Build D:\ruta\corta\b-ansi
#   .\herramientas\compilar.ps1 -Variante espnn -Build <dir> -Lotes <dir lotes> -Invocaciones 3   # F1
#   .\herramientas\compilar.ps1 -Variante espnn -Build D:\nyb\detusb `
#       -Modelos firmware\tflm-esp-nn-arena\listas\detectores-conteo.csv `
#       -ArenaBytes 1048576 -ArenaPsram -SalidaMaxBytes 16384 -ParticionGrande `
#       -DetectorUsb -Invocaciones 11
#
# Variantes: espnn (base), ansi_c, sin_espnn, dcache32, cpu160 y cpu1. Cada una añade
# sdkconfig.defaults.<variante> a sdkconfig.defaults (un factor cada vez).
# -Lotes activa F1 (NY_LOTES_DIR); -Invocaciones, -PausaCicloMs, -F1Reps y
# -F1Ciclos se pasan a CMake como NY_INVOCACIONES, NY_PAUSA_CICLO_MS, NY_F1_REPS
# y NY_F1_CICLOS. -ArenaPsram y -DobleNucleo activan NY_ARENA_PSRAM y
# NY_ESPNN_DOBLE_NUCLEO. -ArenaBytes fija NY_ARENA_BYTES; -ScratchPre reserva ese
# scratch (B) del worker de ESP-NN al inicio y -ScratchPsram lo fuerza a PSRAM
# (requieren -DobleNucleo).
#
# Parámetros de build de la Fase I de 1chan (véase README.md):
#   -Modelos <lista.csv>  lista de modelos (NY_MODELOS); por defecto, los 3 del PR #68.
#   -ArenaBytes <B>       tamaño de la arena (NY_ARENA_BYTES); por defecto 245760.
#   -ArenaPsram           arena en la PSRAM (NY_ARENA_PSRAM=1); por defecto, RAM interna.
#   -DetectorUsb          compila la interfaz de conteo USB (NY_DETECTOR_USB=1).
#   -MaxOps <n>           operadores del perfil por operador (NY_MAX_OPS); por defecto 128.
#   -ParticionGrande      añade sdkconfig.defaults.particion_grande (aplicación de 0xFF0000 B).
#
# Parámetros de build de la Fase I de 1chan (véase README.md):
#   -Modelos <lista.csv>  lista de modelos (NY_MODELOS); por defecto, los 3 del PR #68.
#   -ArenaBytes <B>       tamaño de la arena (NY_ARENA_BYTES); por defecto 245760.
#   -ArenaPsram           arena en la PSRAM (NY_ARENA_PSRAM=1); por defecto, RAM interna.
#   -MaxOps <n>           operadores del perfil por operador (NY_MAX_OPS); por defecto 128.
#   -SalidaMaxBytes <n>   mayor salida comparable (NY_SALIDA_MAX_B); por defecto 4096.
#   -ParticionGrande      añade sdkconfig.defaults.particion_grande (aplicación de 0xFF0000 B).
#
# Requiere las variables de entorno NY_ESP_TFLITE_MICRO_DIR (esp-tflite-micro en
# 131773e6) y NY_ESP_NN_DIR (esp-nn en 9f16d67, v1.6.0). Las rutas de los
# modelos se pueden sobrescribir con NY_MODELO_MCUNET_IN0,
# NY_MODELO_MICRONETS_VWW2 y NY_MODELO_PERSON_DETECT (véase main/CMakeLists.txt).
# Se recomienda un directorio de build corto, fuera del repositorio.
param(
    [ValidateSet("espnn", "ansi_c", "sin_espnn", "dcache32", "cpu160", "cpu1")] [string] $Variante = "espnn",
    [Parameter(Mandatory = $true)] [string] $Build,
    [string] $Lotes = "",
    [int] $Invocaciones = 0,
    [int] $PausaCicloMs = 0,
    [int] $F1Reps = 0,
    [int] $F1Ciclos = 0,
    [string] $Modelos = "",
    [int] $ArenaBytes = 0,
    [switch] $ArenaPsram,
    [switch] $DetectorUsb,
    [string] $DetectorRustLib = "",
    [int] $MaxOps = 0,
    [int] $SalidaMaxBytes = 0,
    [switch] $ParticionGrande,
    [switch] $DobleNucleo,
    [int] $ScratchPre = 0,
    [switch] $ScratchPsram,
    [string] $PerfilIdf = "C:\Espressif\tools\Microsoft.v5.5.4.PowerShell_profile.ps1"
)
$ErrorActionPreference = "Stop"
foreach ($v in "NY_ESP_TFLITE_MICRO_DIR", "NY_ESP_NN_DIR") {
    if (-not (Test-Path env:$v)) { throw "Falta la variable de entorno $v" }
}
. $PerfilIdf *> $null
$proyecto = Split-Path -Parent $PSScriptRoot
$build = $Build -replace '\\', '/'
$defaults = if ($Variante -eq "espnn") { "sdkconfig.defaults" } else { "sdkconfig.defaults;sdkconfig.defaults.$Variante" }
$extra = @("-D", "NY_VARIANTE=$Variante")
if ($Invocaciones -gt 0) { $extra += @("-D", "NY_INVOCACIONES=$Invocaciones") }
if ($PausaCicloMs -gt 0) { $extra += @("-D", "NY_PAUSA_CICLO_MS=$PausaCicloMs") }
if ($F1Reps -gt 0) { $extra += @("-D", "NY_F1_REPS=$F1Reps") }
if ($F1Ciclos -gt 0) { $extra += @("-D", "NY_F1_CICLOS=$F1Ciclos") }
if ($Modelos) { $extra += @("-D", "NY_MODELOS=$($Modelos.Replace('\', '/'))") }
if ($ArenaBytes -gt 0) { $extra += @("-D", "NY_ARENA_BYTES=$ArenaBytes") }
if ($ArenaPsram) { $extra += @("-D", "NY_ARENA_PSRAM=1") }
if ($DetectorUsb) { $extra += @("-D", "NY_DETECTOR_USB=1") }
if ($DetectorRustLib -and -not $DetectorUsb) { throw "-DetectorRustLib requiere -DetectorUsb" }
$libRust = if ($DetectorRustLib) { (Resolve-Path $DetectorRustLib).Path.Replace('\','/') } else { "" }
$extra += @("-D", "NY_DETECTOR_RUST_LIB=$libRust")
if ($MaxOps -gt 0) { $extra += @("-D", "NY_MAX_OPS=$MaxOps") }
if ($SalidaMaxBytes -gt 0) { $extra += @("-D", "NY_SALIDA_MAX_B=$SalidaMaxBytes") }
if ($ParticionGrande) { $defaults += ";sdkconfig.defaults.particion_grande" }
# F2: H2e (arena en PSRAM) y H2h (ESP-NN de doble núcleo); F3 imprime HEAP siempre.
if ($DobleNucleo) { $extra += @("-D", "NY_ESPNN_DOBLE_NUCLEO=1") }
if ($ScratchPre -gt 0) { $extra += @("-D", "NY_ESPNN_SCRATCH_PRE=$ScratchPre") }
if ($ScratchPsram) { $extra += @("-D", "NY_ESPNN_SCRATCH_PSRAM=1") }
if ($Lotes) { $env:NY_LOTES_DIR = $Lotes } else { Remove-Item env:NY_LOTES_DIR -ErrorAction SilentlyContinue }
Push-Location $proyecto
try {
    idf.py -B $build -D "SDKCONFIG=$build/sdkconfig" -D "SDKCONFIG_DEFAULTS=$defaults" @extra set-target esp32s3
    if ($LASTEXITCODE -ne 0) { throw "set-target falló ($LASTEXITCODE)" }
    idf.py -B $build -D "SDKCONFIG=$build/sdkconfig" -D "SDKCONFIG_DEFAULTS=$defaults" @extra build
    if ($LASTEXITCODE -ne 0) { throw "build falló ($LASTEXITCODE)" }
} finally {
    Pop-Location
}
