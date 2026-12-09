# Compila el firmware ESP-IDF de NEUROYAMS LAB (TFLM + ESP-NN, motores Rust y núcleo Rust).
#
#   .\herramientas\compilar.ps1 -Build D:\ruta\corta\b-idf [-Variante B0|B1|B2|B3]
#
# 0. (B2 y B3) Genera el código AOT de los modelos con scripts/fase2/generar_aot.py, fuera del repositorio.
# 1. Compila el núcleo Rust (nucleo-ffi) como biblioteca estática con el toolchain `esp`.
# 2. Compila el proyecto con ESP-IDF v5.5.4 y enlaza esa biblioteca.
# 3. Guarda el tamaño de las secciones del ELF (`tamanos-secciones-<variante>.txt`).
#
# -Variante elige el build diferencial de la Fase II (diseño §7.7); todos usan el mismo sdkconfig:
#   B0  solo motores de diagnóstico (característica `sin-tflm` y NY_CON_TFLM=OFF)
#   B1  + tflm-esp-nn (predeterminado: el firmware de siempre)
#   B2  + rust-equivalente (característica `equivalente`)
#   B3  + rust-optimizado (característica `optimizado`; requiere la rama implementacion/fase2-optimizada)
#
# Dependencias (las mismas que firmware/tflm-esp-nn-arena de 1chan, PR #68):
#   NY_ESP_TFLITE_MICRO_DIR  esp-tflite-micro en 131773e66a9860ae88a32bde952676af4615f338
#   NY_ESP_NN_DIR            esp-nn en 9f16d67ff3fd238976f39904f8afcd8f6a1f43f6 (v1.6.0)
# Si no están definidas, se usan los clones completos con los que compiló 1chan,
# <NEUROYAMS-LAB>\tmp-mcu\esp-tflite-micro y \esp-nn (upstream\esp-tflite-micro no trae
# third_party/), y se comprueba que estén en esos commits. Los modelos: ver main/CMakeLists.txt.
param(
    [Parameter(Mandatory = $true)] [string] $Build,
    [ValidateSet("B0", "B1", "B2", "B3")] [string] $Variante = "B1",
    [string] $PerfilIdf = "C:\Espressif\tools\Microsoft.v5.5.4.PowerShell_profile.ps1",
    # Código AOT generado (fuera del repositorio) e intérprete de Python con TensorFlow para el generador.
    [string] $NyAotDir = "",
    [string] $Python = ""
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

$caracteristicas = @{ "B0" = "sin-tflm"; "B1" = ""; "B2" = "equivalente"; "B3" = "optimizado" }[$Variante]
$conTflm = if ($Variante -eq "B0") { "OFF" } else { "ON" }
Write-Host "Variante $Variante (características Rust: '$caracteristicas', NY_CON_TFLM=$conTflm)"

# 0. Código AOT de los modelos (solo los builds con motores Rust). No se escribe en el repositorio.
if ($Variante -in @("B2", "B3")) {
    if (-not $NyAotDir) { $NyAotDir = Join-Path $lab "tmp-fase2\aot" }
    if (-not $Python) { $Python = Join-Path $lab ".tflite-venv\Scripts\python.exe" }
    $repo = (Resolve-Path (Join-Path $proyecto "..\..\..")).Path
    $variantesAot = if ($Variante -eq "B3") { "ambas" } else { "equivalente" }
    & $Python -I (Join-Path $repo "scripts\fase2\generar_aot.py") --lab $lab --variante $variantesAot --salida $NyAotDir
    if ($LASTEXITCODE -ne 0) { throw "generar_aot.py falló ($LASTEXITCODE)" }
    $env:NY_AOT_DIR = $NyAotDir.Replace([char]92, [char]47)
}

# 1. Núcleo Rust. Cada build deja su biblioteca en su propio directorio, fuera del repositorio.
# Junto al build de IDF y no dentro: idf.py se niega a limpiar un directorio que no es suyo.
$rustDir = "$Build-rust"
$env:CARGO_TARGET_DIR = $rustDir
Push-Location (Join-Path $proyecto "nucleo-ffi")
try {
    if ($caracteristicas) { cargo +esp build --release --features $caracteristicas } else { cargo +esp build --release }
    if ($LASTEXITCODE -ne 0) { throw "cargo build falló ($LASTEXITCODE)" }
} finally { Pop-Location }
Remove-Item Env:CARGO_TARGET_DIR
$env:NY_NUCLEO_LIB = Join-Path $rustDir "xtensa-esp32s3-none-elf\release\libneuroyams_lab_idf_ffi.a"
$env:NY_CON_TFLM = $conTflm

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

# 3. Tamaño de las secciones del ELF (para la tabla de builds diferenciales; scripts/fase2/tabla_tamanos.py).
$size = Get-Command xtensa-esp32s3-elf-size -ErrorAction SilentlyContinue
if ($size) {
    $salida = Join-Path $Build "tamanos-secciones-$Variante.txt"
    & $size.Source -A (Join-Path $Build "neuroyams_lab_fw_idf.elf") | Set-Content $salida
    Write-Host "Secciones de $Variante en $salida"
} else {
    Write-Warning "No se encontró xtensa-esp32s3-elf-size en el PATH de ESP-IDF: sin tabla de secciones"
}
