<#
Lanza NEUROYAMS LAB con el entorno NEUROYAMS-LAB\.lab-venv.
  .\lanzar.ps1              abre la aplicación de escritorio
  .\lanzar.ps1 -Expo        abre el modo expo: ¿hay una persona en cada video?
  .\lanzar.ps1 -Pruebas     ejecuta pytest en lugar de abrir la aplicación
Si el entorno no existe, ejecute antes .\instalar.ps1.
#>
param([switch]$Pruebas, [switch]$Expo)
$ErrorActionPreference = "Stop"
$lab = $PSScriptRoot
$raiz = if ($env:NEUROYAMS_LAB_RAIZ) { $env:NEUROYAMS_LAB_RAIZ } else { (Resolve-Path (Join-Path $lab "..\..")).Path }
$py = Join-Path $raiz ".lab-venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "No existe $py. Ejecute .\instalar.ps1 primero." }
Set-Location $lab
if ($Pruebas) { & $py -m pytest -q; exit $LASTEXITCODE }
if ($Expo) { & $py -m neuroyams_lab --expo } else { & $py -m neuroyams_lab }
exit $LASTEXITCODE
