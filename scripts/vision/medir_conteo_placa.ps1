[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string] $Build,
    [string] $Puerto = "COM12",
    [string] $Video = "",
    [string] $Resultados = "",
    [switch] $SoloContinuo,
    # Motores del firmware a medir. Con más de un motor, o uno distinto de TFLM, cada caso lleva el
    # motor como prefijo: <motor>-<detector>-<envío>.
    [string[]] $Motores = @("tflm-esp-nn"),
    [ValidateSet("reducido", "completo")] [string[]] $Envios = @("reducido", "completo"),
    [switch] $SinContinuo,
    [int] $TimeoutGuiS = 300,
    [string] $MotorContinuo = "tflm-esp-nn"
    [switch] $SoloContinuo
)

$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$labRoot = (Resolve-Path (Join-Path $repo "..")).Path
$python = Join-Path $labRoot ".lab-venv\Scripts\python.exe"
$esptoolPython = "C:\Espressif\tools\python\v5.5.4\venv\Scripts\python.exe"
$verificador = Join-Path $repo "lab\herramientas\verificar_gui_conteo.py"
$verificadorContinuo = Join-Path $repo "lab\herramientas\medir_gui_conteo_continuo.py"
$shaB3 = "E27B6BD24290B574B41281218479B3A5E9E13B5F1E80B63AB0EB0CA83532FB5C"
$referencia = Join-Path $labRoot "respaldos-flash\2026-12-09-lab-b3v2\flash-referencia-lab-b3v2.bin"
$macPlaca = "AC:27:6E:AA:E9:1C"

if (-not $Video) {
    $Video = Join-Path $labRoot "Personas caminando y corriendo por un puente en la ciudad - TUTOGRAMA (1080p, h264).mp4"
}
if (-not $Resultados) {
    $sello = Get-Date -Format "yyyy-MM-dd-HHmmss"
    $Resultados = Join-Path $repo "results\laboratorio\neuroyams-lab\${sello}-conteo-puente"
}
$Resultados = [IO.Path]::GetFullPath($Resultados)
$Build = (Resolve-Path $Build).Path

foreach ($path in @($python, $esptoolPython, $verificador, $verificadorContinuo, $referencia, $Video,
                     (Join-Path $Build "bootloader\bootloader.bin"),
                     (Join-Path $Build "partition_table\partition-table.bin"),
                     (Join-Path $Build "tflm_esp_nn_arena.bin"))) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Falta un archivo necesario: $path"
    }
}
if ((Get-FileHash -LiteralPath $referencia).Hash -ne $shaB3) {
    throw "El respaldo de referencia B3-v2 no coincide con SHA-256 $shaB3"
}
if (Test-Path -LiteralPath $Resultados) {
    if (-not $SoloContinuo) {
        throw "La carpeta de resultados ya existe: $Resultados"
    }
}
elseif ($SoloContinuo) {
    throw "-SoloContinuo requiere una carpeta de resultados existente: $Resultados"
}
else {
    New-Item -ItemType Directory -Path $Resultados | Out-Null
}

$pruebaPuerto = @"
import sys
from serial.tools import list_ports
puerto = next((p for p in list_ports.comports() if p.device.upper() == sys.argv[1].upper()), None)
if puerto is None or (puerto.serial_number or "").upper() != sys.argv[2]:
    print(f"Puerto o número de serie inesperado: {puerto}")
    raise SystemExit(2)
print(f"{puerto.device} {puerto.vid:04X}:{puerto.pid:04X} {puerto.serial_number}")
"@
$identidadPuerto = & $python -c $pruebaPuerto $Puerto $macPlaca 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "No se identificó la placa esperada ($macPlaca) en $Puerto"
}

$evidenciaTmp = Join-Path $labRoot "tmp-det-medicion"
New-Item -ItemType Directory -Path $evidenciaTmp -Force | Out-Null
$run = Join-Path $evidenciaTmp ("gui-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Path $run | Out-Null
$antes = Join-Path $run "flash-antes.bin"
$despues = Join-Path $run "flash-restaurada.bin"

& espflash read-flash --chip esp32s3 --port $Puerto 0x0 0x1000000 $antes *> (Join-Path $run "lectura-inicial.log")
if ($LASTEXITCODE -ne 0) {
    throw "No se pudo respaldar la flash antes de la prueba. Evidencia: $run"
}
$shaAntes = (Get-FileHash -LiteralPath $antes).Hash
if ($shaAntes -ne $shaB3) {
    throw "La flash inicial no es B3-v2. El respaldo se conserva en $antes (SHA-256 $shaAntes)"
}

$conPrefijo = $Motores.Count -gt 1 -or $Motores[0] -ne "tflm-esp-nn"
$casos = foreach ($motor in $Motores) {
    foreach ($det in @(@("swift", "swift-yolo-person-192"), @("tinyengine", "tinyengine-detection"))) {
        foreach ($envio in $Envios) {
            $nombre = "$($det[0])-$envio"
            if ($conPrefijo) { $nombre = "$motor-$nombre" }
            @{ Nombre = $nombre; Modelo = $det[1]; Envio = $envio; Motor = $motor }
        }
    }
}
$casos = @(
    @{ Nombre = "swift-reducido"; Modelo = "swift-yolo-person-192"; Envio = "reducido" },
    @{ Nombre = "swift-completo"; Modelo = "swift-yolo-person-192"; Envio = "completo" },
    @{ Nombre = "tinyengine-reducido"; Modelo = "tinyengine-detection"; Envio = "reducido" },
    @{ Nombre = "tinyengine-completo"; Modelo = "tinyengine-detection"; Envio = "completo" }
)
$flashIntentado = $false
$falloPrueba = $null

try {
    Push-Location $Build
    try {
        $flashIntentado = $true
        & $esptoolPython -m esptool --chip esp32s3 -p $Puerto -b 460800 --before default_reset --after watchdog_reset `
            write_flash --flash_mode dio --flash_size 16MB --flash_freq 80m `
            0x0 bootloader\bootloader.bin 0x8000 partition_table\partition-table.bin `
            0x10000 tflm_esp_nn_arena.bin *> (Join-Path $run "instalacion-detector.log")
        if ($LASTEXITCODE -ne 0) {
            throw "Falló la instalación del firmware detector. Evidencia: $run"
        }
    }
    finally {
        Pop-Location
    }

    Start-Sleep -Seconds 8
    if (-not $SoloContinuo) {
        foreach ($caso in $casos) {
            $destino = Join-Path $Resultados $caso.Nombre
            $argumentos = @(
                $verificador,
                "--puerto", $Puerto,
                "--video", $Video,
                "--salida", $destino,
                "--modelo", $caso.Modelo,
                "--envio", $caso.Envio,
                "--motor", $caso.Motor,
                "--timeout-s", "$TimeoutGuiS",
                "--timeout-s", "300",
                "--indices", "0", "310", "610"
            )
            $salidaProceso = & $python @argumentos 2>&1
            $codigo = $LASTEXITCODE
            $salidaProceso | Set-Content -LiteralPath (Join-Path $run ($caso.Nombre + ".log")) -Encoding utf8
            if ($codigo -ne 0) {
                throw "Falló la verificación GUI $($caso.Nombre), código $codigo. Evidencia: $run"
            }
        }
    }

    $pruebaSello = Get-Date -Format "HHmmss"
    $continuo = if ($SinContinuo) { @() } else { @("swift-yolo-person-192", "tinyengine-detection") }
    foreach ($modelo in $continuo) {
    foreach ($modelo in @("swift-yolo-person-192", "tinyengine-detection")) {
        $nombre = if ($modelo -eq "swift-yolo-person-192") { "swift" } else { "tinyengine" }
        $smoke = Join-Path $run "smoke-$nombre-$pruebaSello"
        $argumentosSmoke = @(
            $verificadorContinuo,
            "--puerto", $Puerto,
            "--video", $Video,
            "--salida", $smoke,
            "--modelo", $modelo,
            "--envio", "reducido",
            "--motor", $MotorContinuo,
            "--cuadros", "1",
            "--timeout-s", "120"
        )
        $salidaSmoke = & $python @argumentosSmoke 2>&1
        $codigoSmoke = $LASTEXITCODE
        $salidaSmoke | Set-Content -LiteralPath (Join-Path $run ("continuo-smoke-$nombre.log")) -Encoding utf8
        if ($codigoSmoke -ne 0) {
            throw "Falló la prueba de inicio continuo $nombre, código $codigoSmoke. Evidencia: $run"
        }

        $prefijoContinuo = if ($MotorContinuo -ne "tflm-esp-nn") { "$MotorContinuo-" } else { "" }
        $destino = Join-Path $Resultados "continuo-$prefijoContinuo$nombre-reducido"
        $destino = Join-Path $Resultados "continuo-$nombre-reducido"
        $argumentos = @(
            $verificadorContinuo,
            "--puerto", $Puerto,
            "--video", $Video,
            "--salida", $destino,
            "--modelo", $modelo,
            "--envio", "reducido",
            "--motor", $MotorContinuo
            "--envio", "reducido"
        )
        $salidaProceso = & $python @argumentos 2>&1
        $codigo = $LASTEXITCODE
        $salidaProceso | Set-Content -LiteralPath (Join-Path $run ("continuo-$nombre.log")) -Encoding utf8
        if ($codigo -ne 0) {
            throw "Falló la medición continua $nombre, código $codigo. Evidencia: $run"
        }
    }
}
catch {
    $falloPrueba = $_
}
finally {
    if ($flashIntentado) {
        $restaurado = $false
        for ($intento = 1; $intento -le 2 -and -not $restaurado; $intento++) {
            & espflash write-bin --chip esp32s3 --port $Puerto 0x0 $referencia *> (Join-Path $run "restauracion-$intento.log")
            if ($LASTEXITCODE -ne 0) {
                continue
            }
            & espflash read-flash --chip esp32s3 --port $Puerto 0x0 0x1000000 $despues *> (Join-Path $run "verificacion-restauracion-$intento.log")
            if ($LASTEXITCODE -eq 0 -and (Get-FileHash -LiteralPath $despues).Hash -eq $shaB3) {
                $restaurado = $true
            }
        }
        if (-not $restaurado) {
            throw "No se verificó la restauración B3-v2. Conservé los respaldos y registros en $run"
        }
        Remove-Item -LiteralPath $antes, $despues -ErrorAction SilentlyContinue
        "B3-v2 restaurado y verificado. SHA-256 $shaB3" |
            Set-Content -LiteralPath (Join-Path $run "estado-restauracion.txt") -Encoding utf8
    }
}

if ($falloPrueba) {
    throw $falloPrueba
}
"Prueba terminada. Resultados: $Resultados. Evidencia de restauración: $run"
