<#
Crea NEUROYAMS-LAB\.lab-venv (Python 3.11) si no existe e instala la aplicación.
No modifica ningún otro entorno virtual (.tflite-venv, .reverse-venv, ...).
TensorFlow no se instala aquí: el motor TFLite del host usa .tflite-venv sin tocarlo.
#>
$ErrorActionPreference = "Stop"
$lab = $PSScriptRoot
$raiz = if ($env:NEUROYAMS_LAB_RAIZ) { $env:NEUROYAMS_LAB_RAIZ } else { (Resolve-Path (Join-Path $lab "..\..")).Path }
$venv = Join-Path $raiz ".lab-venv"
$py = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Creando $venv con Python 3.11..."
    & py -3.11 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno (¿está instalado Python 3.11?)." }
}
Set-Location $lab
& $py -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Falló pip install -r requirements.txt" }
& $py -m pip install -e .
if ($LASTEXITCODE -ne 0) { throw "Falló pip install -e ." }
Write-Host "Listo. Ejecute .\lanzar.ps1"
