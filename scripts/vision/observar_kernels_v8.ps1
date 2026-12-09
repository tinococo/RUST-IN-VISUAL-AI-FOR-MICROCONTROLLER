param([string]$Tract = "../tinyissimo-tract", [Parameter(Mandatory)][string]$Lldb)
$ErrorActionPreference = "Stop"
$ruta = (Resolve-Path $Tract).Path
$ejecutable = Join-Path $ruta "target/release/tinyissimo-tract.exe"
if ((Get-FileHash $ejecutable).Hash -ne "118d86ba7f78a797b0b350d48de03828a558c4e995ceb5422343d225fdcd7f42") {
    throw "El ejecutable no corresponde al mapa de direcciones auditado."
}
$resultados = (Resolve-Path "$PSScriptRoot/../../results/modelos/ingenieria-tinyissimo-v8").Path

$trabajo = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))
Copy-Item "$ruta/fixtures","$ruta/models" $trabajo -Recurse
$archivo = Join-Path $trabajo "comandos.lldb"
$simbolos = Import-Csv "$resultados/simbolos-x64.csv"
$ordenes = @("process launch -s")
foreach ($s in $simbolos) {
    $ordenes += "script bp=lldb.target.BreakpointCreateBySBAddress(lldb.target.modules[0].ResolveFileAddress($($s.direccion_preferida))); bp.SetOneShot(True)"
}
$ordenes += "script lldb.debugger.HandleCommand('continue') if lldb.process.GetState()==lldb.eStateStopped else None"
# Una parada por símbolo al alcanzar su primera instrucción.
1..$simbolos.Count | ForEach-Object { $ordenes += "script lldb.debugger.HandleCommand('continue') if lldb.process.GetState()==lldb.eStateStopped else None" }
$ordenes | Set-Content $archivo -Encoding ascii
Push-Location $trabajo
try {
    $log = & $Lldb -b $ejecutable -s $archivo 2>&1
    $log | Set-Content "$trabajo/depuracion.txt"
    $log | Select-String 'stop reason|RUST_VALIDATION|exited with status|error:' | ForEach-Object { $_.Line }
    if ($LASTEXITCODE -ne 0 -or -not ($log -match "exited with status = 0\b")) {
        throw "La depuración no terminó correctamente. Consulte $trabajo/depuracion.txt"
    }
} finally { Pop-Location }
Write-Output "Registro completo en $trabajo"
