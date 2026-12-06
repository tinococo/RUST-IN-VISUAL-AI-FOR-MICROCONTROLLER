#!/bin/sh
# Perfil completo de un ONNX en host (Windows x64): latencia, muestreo propio, ETW (xperf),
# simbolización, atribución por operador, cuantificación y desensamblado de los kernels.
#
# Uso (Git Bash, consola de administrador para ETW):
#   sh scripts/vision/perfilar_modelo.sh <nombre> <modelo.onnx> <entrada.f32> <dir_resultados>
#
# Variables opcionales: ITER (3000), CALENT (30), SIN_ETW=1 para omitir xperf y
# NEUROYAMS_AFINIDAD (0xFFF: núcleos P de la i7-13650HX; cadena vacía para no fijarla).
# Requisitos: binarios compilados de firmware/perfil-tinyissimo y firmware/muestreador-cpu,
# LLVM en el PATH, Windows Performance Toolkit y los PDB de Microsoft en herramientas/simbolos-ms.
set -eu
NOMBRE=$1; ONNX=$2; ENTRADA=$3; DEST=$4
ITER=${ITER:-3000}; CALENT=${CALENT:-30}
# Núcleos P de la i7-13650HX (procesadores lógicos 0-11); vacío = sin fijar.
export NEUROYAMS_AFINIDAD=${NEUROYAMS_AFINIDAD-0xFFF}
RAIZ=$(cd "$(dirname "$0")/../.." && pwd)
LAB=$(cd "$RAIZ/.." && pwd)
BUCLE="$TEMP/neuroyams-perfil-target/release/bucle_inferencia.exe"
GRAFO="$TEMP/neuroyams-grafo-target/release/volcar_grafo.exe"
MUESTREADOR="$TEMP/neuroyams-muestreador-target/release/muestreador-cpu.exe"
XPERF="/c/Program Files (x86)/Windows Kits/10/Windows Performance Toolkit/xperf.exe"
SIMBOLOS="$LAB/herramientas/simbolos-ms"
TRABAJO="$TEMP/neuroyams-perfil-$NOMBRE"
mkdir -p "$TRABAJO" "$DEST"

# 1. Binario fijado: las direcciones de las muestras solo valen para este .exe y su .pdb.
cp "$BUCLE" "$TRABAJO/bucle_inferencia.exe"
cp "${BUCLE%.exe}.pdb" "$TRABAJO/bucle_inferencia.pdb"
EXE="$TRABAJO/bucle_inferencia.exe"
# Solo el nombre del archivo: las rutas absolutas contienen el usuario del equipo.
for f in "$EXE" "$TRABAJO/bucle_inferencia.pdb" "$ONNX" "$ENTRADA"; do
    echo "$(sha256sum "$f" | cut -c1-64)  $(basename "$f")"
done > "$DEST/sha256.txt"

# 2. Grafo optimizado de Tract.
"$GRAFO" "$ONNX" "$DEST/grafo.csv"

# 3. Latencia sin perfilador.
"$EXE" "$ONNX" "$ENTRADA" "$CALENT" "$ITER" "$DEST/latencias-sin-perfilador.csv" 2>/dev/null > "$DEST/sin-perfilador.txt"
LAT=$(sed -n 's/.*media_ms=\([0-9.]*\).*/\1/p' "$DEST/sin-perfilador.txt")

# 4. Muestreador propio (sin administrador).
"$MUESTREADOR" 500 1500 "$TRABAJO/muestras.tsv" -- "$EXE" "$ONNX" "$ENTRADA" "$CALENT" "$ITER" \
    "$DEST/latencias-con-muestreador.csv" > "$DEST/con-muestreador.txt" 2>&1
gzip -c "$TRABAJO/muestras.tsv" > "$DEST/muestras-propias.tsv.gz"
python -I "$RAIZ/scripts/vision/simbolizar_muestras.py" "$TRABAJO/muestras.tsv" "$EXE" "$DEST/propio" "$SIMBOLOS" > /dev/null
python -I "$RAIZ/scripts/vision/atribuir_operadores.py" "$DEST/propio" > "$DEST/propio/resumen.txt"

# 5. ETW con el registrador del kernel (requiere administrador).
if [ "${SIN_ETW:-0}" != 1 ]; then
    W=$(cygpath -w "$TRABAJO")
    "$XPERF" -setprofint 2500 cached > /dev/null
    "$XPERF" -on PROC_THREAD+LOADER+PROFILE+VIRT_ALLOC -stackwalk Profile -f "$W\\kernel.etl" > /dev/null
    "$EXE" "$ONNX" "$ENTRADA" "$CALENT" "$ITER" "$DEST/latencias-con-etw.csv" > "$DEST/con-etw.txt" 2>/dev/null
    "$XPERF" -d "$W\\traza.etl" > /dev/null
    "$XPERF" -i "$W\\traza.etl" -o "$W\\volcado.txt" -a dumper -stacktimeshifting > /dev/null 2>&1 || true
    python -I "$RAIZ/scripts/vision/convertir_etw.py" "$TRABAJO/volcado.txt" bucle_inferencia.exe "$TRABAJO/etw.tsv" > "$DEST/etw-conversion.txt"
    gzip -c "$TRABAJO/etw.tsv" > "$DEST/muestras-etw.tsv.gz"
    gzip -9 -c "$TRABAJO/etw-memoria.tsv" > "$DEST/eventos-memoria-virtual.tsv.gz"
    python -I "$RAIZ/scripts/vision/simbolizar_muestras.py" "$TRABAJO/etw.tsv" "$EXE" "$DEST/etw" "$SIMBOLOS" > /dev/null
    python -I "$RAIZ/scripts/vision/atribuir_operadores.py" "$DEST/etw" > "$DEST/etw/resumen.txt"
    # Núcleo de CPU de cada muestra del hilo principal (P o E en procesadores híbridos).
    HILO=$(sed -n 's/.*hilo=\([0-9]*\) .*/\1/p' "$TRABAJO/etw.tsv" | head -1)
    grep -F "SampledProfile," "$TRABAJO/volcado.txt" | grep -F "bucle_inferencia.exe (" | \
        awk -F, -v h="$HILO" '$4+0==h {print $6+0}' | sort -n | uniq -c > "$DEST/etw/cpu-por-muestra.txt"
    FUENTE="$DEST/etw"
else
    FUENTE="$DEST/propio"
fi

# 6. Cuantificación con la latencia sin perfilador.
python -I "$RAIZ/scripts/vision/cuantificar_operadores.py" "$DEST/grafo.csv" "$FUENTE/operadores.csv" "$LAT" \
    "$DEST/cuantificacion.csv" > /dev/null

# 7. Desensamblado de los kernels ensamblados de tract-linalg con muestras.
KERNELS=$(awk -F, 'NR>1 && $1 ~ /^fma_/ {print $1}' "$FUENTE/hojas.csv" | sort -u | tr '\n' ' ')
if [ -n "$KERNELS" ]; then
    MUESTRAS="$TRABAJO/muestras.tsv"
    [ -f "$TRABAJO/etw.tsv" ] && MUESTRAS="$TRABAJO/etw.tsv"
    # shellcheck disable=SC2086
    "$LAB/.reverse-venv/Scripts/python.exe" -I "$RAIZ/scripts/vision/desensamblar_kernels.py" "$EXE" "$TRABAJO/bucle_inferencia.pdb" \
        "$DEST/kernels" "$MUESTRAS" $KERNELS > /dev/null
fi
echo "$NOMBRE: latencia sin perfilador $LAT ms; resultados en $DEST"
