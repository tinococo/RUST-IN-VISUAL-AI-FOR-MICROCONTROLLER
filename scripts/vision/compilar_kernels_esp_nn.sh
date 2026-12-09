#!/usr/bin/env bash
# Compila para ESP32-S3 los kernels de ESP-NN que ejecutan las capas dominantes
# de NEUROYAMS y guarda su desensamblado completo.
#
# No modifica `upstream/`: los objetos van a un directorio de compilación
# temporal y solo los desensamblados y el registro quedan en `results/`.
#
# Uso (Git Bash):
#   scripts/vision/compilar_kernels_esp_nn.sh [DIR_COMPILACION]
# Variables opcionales: ESP_NN, IDF, TC, SALIDA.
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
ESP_NN="${ESP_NN:-$RAIZ/../upstream/esp-nn}"
IDF="${IDF:-/c/esp/v5.5.4/esp-idf}"
TC="${TC:-$HOME/.rustup/toolchains/esp/xtensa-esp-elf/bin}"
SALIDA="${SALIDA:-$RAIZ/results/runtime/kernels-esp-nn/desensamblado}"
BUILD="${1:-${TMPDIR:-/tmp}/neuroyams-esp-nn-build}"

CC="$TC/xtensa-esp32s3-elf-gcc"
OBJDUMP="$TC/xtensa-esp32s3-elf-objdump"
NM="$TC/xtensa-esp32s3-elf-nm"

mkdir -p "$BUILD/stub" "$SALIDA"
ESP_NN="$(cd "$ESP_NN" && pwd)"
BUILD="$(cd "$BUILD" && pwd)"

# Sustituye rutas locales por marcadores para que los artefactos no dependan
# de la máquina ni expongan directorios de usuario.
limpiar() {
  sed -e "s#$BUILD#<build>#g" -e "s#$ESP_NN#<esp-nn>#g" -e "s#$IDF#<esp-idf>#g"       -e "s#$TC#<toolchain>#g" -e "s#$HOME#~#g"
}

# sdkconfig.h mínimo. En ESP-IDF este archivo llega a cada unidad de
# traducción de forma transitiva (newlib/platform_include/sys/cdefs.h lo
# incluye). Aquí se fuerza con `-include` para que las guardas
# CONFIG_IDF_TARGET_ESP32S3 / CONFIG_IDF_TARGET_ARCH_XTENSA de
# common_functions.h se evalúen igual que en una compilación con ESP-IDF.
# CONFIG_NN_SKIP_NUDGE queda sin definir (valor por defecto `n` del Kconfig).
cat > "$BUILD/stub/sdkconfig.h" <<'EOF'
/* sdkconfig.h mínimo para compilar ESP-NN fuera de ESP-IDF (NEUROYAMS). */
#pragma once
#define CONFIG_IDF_TARGET "esp32s3"
#define CONFIG_IDF_TARGET_ESP32S3 1
#define CONFIG_IDF_TARGET_ARCH_XTENSA 1
#define CONFIG_IDF_TARGET_ARCH "xtensa"
#define CONFIG_SOC_CPU_CORES_NUM 2
#define CONFIG_NN_OPTIMIZED 1
#define CONFIG_NN_OPTIMIZATIONS 1
#define CONFIG_NN_DUAL_CORE_WORKER_STACK_SIZE 4096
#define CONFIG_ESP32S3_DATA_CACHE_SIZE 0x10000
#define CONFIG_ESP32S3_DATA_CACHE_LINE_SIZE 64
EOF

# Banderas privadas del componente para ESP32-S3 (CMakeLists.txt de ESP-NN):
#   -mlongcalls -fno-unroll-loops -O2 -Wno-unused-function, más -Werror=vla.
# -std=gnu17, -ffunction-sections y -fdata-sections son banderas globales de
# ESP-IDF.
CFLAGS=(-std=gnu17 -O2 -mlongcalls -fno-unroll-loops -Wno-unused-function
        -Werror=vla -ffunction-sections -fdata-sections -DESP_PLATFORM
        -include sdkconfig.h)
INC=(-I"$BUILD/stub" -I"$ESP_NN/include" -I"$ESP_NN/src/common")
# Solo esp_nn_conv_esp32s3.c necesita cabeceras de ESP-IDF
# (esp_memory_utils.h, esp_heap_caps.h y sus dependencias de soc/xtensa).
IDF_INC=(-I"$IDF/components/esp_hw_support/include"
         -I"$IDF/components/heap/include"
         -I"$IDF/components/soc/esp32s3/include"
         -I"$IDF/components/soc/esp32s3/register"
         -I"$IDF/components/soc/include"
         -I"$IDF/components/esp_common/include"
         -I"$IDF/components/esp_rom/include"
         -I"$IDF/components/xtensa/include"
         -I"$IDF/components/xtensa/esp32s3/include")
SFLAGS=(-O2 -mlongcalls)

LOG="$SALIDA/compilacion.log"
{
  echo "# Compilación de kernels ESP-NN para ESP32-S3"
  echo "fecha_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "esp_nn_commit: $(git -C "$ESP_NN" rev-parse HEAD)"
  echo "esp_idf: $(git -C "$IDF" describe --tags 2>/dev/null || echo "$IDF")"
  echo "gcc: $("$CC" --version | head -1)"
  echo "objdump: $("$OBJDUMP" --version | head -1)"
  echo "cflags: ${CFLAGS[*]}" | limpiar
  echo "sflags: ${SFLAGS[*]}"
  echo
} > "$LOG"

# nombre_salida|ruta_relativa|banderas_extra|necesita_idf
FUENTES=(
  "mqm_asm|src/common/esp_nn_multiply_by_quantized_mult_esp32s3.S||"
  "mqm_asm_skip_nudge|src/common/esp_nn_multiply_by_quantized_mult_esp32s3.S|-DSKIP_NUDGE|"
  "mqm_ver1_asm|src/common/esp_nn_multiply_by_quantized_mult_ver1_esp32s3.S||"
  "conv_s8_mult8_1x1|src/convolution/esp_nn_conv_s8_mult8_1x1_esp32s3.S||"
  "conv_s8_1x1_accx|src/convolution/esp_nn_conv_s8_1x1_accx_esp32s3.c||"
  "conv_s8_1x1_1pos|src/convolution/esp_nn_conv_s8_1x1_1pos_esp32s3.c||"
  "dot_s8|src/common/esp_nn_dot_s8_esp32s3.S||"
  "conv_driver|src/convolution/esp_nn_conv_esp32s3.c||idf"
  "dw_s8_kxk|src/convolution/esp_nn_depthwise_conv_s8_kxk_esp32s3.c||"
  "dw_s16_mult1|src/convolution/esp_nn_depthwise_conv_s16_mult1_esp32s3.S||"
  "dw_s8_mult1_3x3_padded|src/convolution/esp_nn_depthwise_conv_s8_mult1_3x3_padded_esp32s3.S||"
  "dw_s8_kx1|src/convolution/esp_nn_depthwise_conv_s8_kx1_esp32s3.S||"
  "dw_driver|src/convolution/esp_nn_depthwise_conv_s8_esp32s3.c||"
  "common_s8_to_s16|src/common/esp_nn_common_functions_esp32s3.S||"
  "add_s8|src/basic_math/esp_nn_add_s8_esp32s3.S||"
)

fallos=0
for entrada in "${FUENTES[@]}"; do
  IFS='|' read -r nombre rel extra idf <<< "$entrada"
  src="$ESP_NN/$rel"
  obj="$BUILD/$nombre.o"
  if [[ "$rel" == *.S ]]; then
    cmd=("$CC" "${SFLAGS[@]}" "${INC[@]}" $extra -c "$src" -o "$obj")
  else
    cmd=("$CC" "${CFLAGS[@]}" "${INC[@]}" $extra)
    [[ -n "$idf" ]] && cmd+=("${IDF_INC[@]}")
    cmd+=(-c "$src" -o "$obj")
  fi
  echo "\$ ${cmd[*]}" | limpiar >> "$LOG"
  if "${cmd[@]}" 2>&1 | limpiar >> "$LOG"; [[ ${PIPESTATUS[0]} -eq 0 ]]; then
    echo "ok $nombre $(sha256sum "$obj" | cut -c1-16)" >> "$LOG"
    {
      echo "# $rel ($nombre) — ESP-NN $(git -C "$ESP_NN" rev-parse --short HEAD)"
      echo "# banderas: ${cmd[*]:1}"
      echo
      (cd "$BUILD" && "$OBJDUMP" -d -r "$nombre.o")
    } | limpiar > "$SALIDA/$nombre.txt"
    {
      echo "## $nombre"
      "$NM" -S --size-sort "$obj"
    } >> "$SALIDA/simbolos.txt.tmp"
  else
    echo "FALLO $nombre" >> "$LOG"
    fallos=$((fallos + 1))
  fi
done
mv "$SALIDA/simbolos.txt.tmp" "$SALIDA/simbolos.txt"
echo "fallos: $fallos" >> "$LOG"
echo "Desensamblados en $SALIDA (fallos: $fallos)"
