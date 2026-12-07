#!/usr/bin/env bash
# Cuenta instrucciones por paso del binario `analysis` de los autores de Nano-U
# en QEMU (Espressif qemu-system-xtensa esp_develop_9.2.2) sin modificar el ELF.
#
# Método: QEMU en modo -icount shift=0,sleep=off y gdb con puntos de ruptura en
# la entrada de main, de predict_quantized, de cada predict_inner::step_k y en
# la dirección de retorno de la primera llamada a predict_quantized en main.
# En predict_quantized se pone ICOUNT=1 e ICOUNTLEVEL=15 (contador de depuración
# de Xtensa: suma uno por instrucción ejecutada) y se imprime en cada marca.
# CCOUNT y el SYSTIMER no sirven: gdb lee valores congelados.
# En main se pone CPENABLE=1: sin ello QEMU termina en _DoubleExceptionVector en
# la primera instrucción de coma flotante. Esto cambia el estado del emulador,
# no el binario. Son instrucciones ejecutadas, no ciclos de la placa.
#
# Uso: perfil_icount_qemu_nanou.sh <ELF> <directorio de trabajo>
# Requiere en PATH: xtensa-esp32s3-elf-{nm,objdump} y espflash; y las variables
# QEMU y GDB con las rutas de qemu-system-xtensa y xtensa-esp32s3-elf-gdb.
set -euo pipefail
ELF="$1"
TRABAJO="$2"
mkdir -p "$TRABAJO"
: "${QEMU:?ruta de qemu-system-xtensa}"
: "${GDB:?ruta de xtensa-esp32s3-elf-gdb}"

MAIN=$(xtensa-esp32s3-elf-nm "$ELF" | awk '$3=="main"{print $1}')
PQ=$(xtensa-esp32s3-elf-nm -C "$ELF" | awk '/predict_quantized$/{print $1}')
LLAMADA=$(xtensa-esp32s3-elf-objdump -d --no-show-raw-insn "$ELF" \
  | awk '/^[0-9a-f]+ <main>:$/,/^$/' | grep -A2 "($PQ <" | grep -m1 callx8 | cut -c1-8)
RETORNO=$(printf "%x" $((0x$LLAMADA + 3)))

GDBX="$TRABAJO/perfil-icount.gdb"
{
  echo "set confirm off"; echo "set pagination off"; echo "target remote :1234"
  echo "break *0x$MAIN"; echo "commands"; echo " silent"; echo " set \$cpenable=1"; echo " continue"; echo "end"
  echo "break *0x$PQ"; echo "commands"; echo " silent"; echo " set \$cpenable=1"
  echo " set \$icount=1"; echo " set \$icountlevel=15"; echo ' printf "PQ %u\n", $icount'; echo " continue"; echo "end"
  xtensa-esp32s3-elf-nm -C "$ELF" | grep -E "predict_inner::step_[0-9]+$" | while read -r a _ n; do
    k=${n##*step_}
    echo "break *0x$a"; echo "commands"; echo " silent"; echo " printf \"S$k %u\\n\", \$icount"; echo " continue"; echo "end"
  done
  echo "break *0x$RETORNO"; echo "commands"; echo " silent"; echo ' printf "FIN %u\n", $icount'
  echo " detach"; echo " quit"; echo "end"; echo "continue"
} > "$GDBX"

espflash save-image --chip esp32s3 --merge -s 4mb "$ELF" "$TRABAJO/imagen-qemu.bin"
"$QEMU" -nographic -machine esp32s3 -drive file="$TRABAJO/imagen-qemu.bin",if=mtd,format=raw \
  -icount shift=0,sleep=off -s -S > "$TRABAJO/qemu.log" 2>&1 &
QPID=$!
sleep 2
"$GDB" -batch -x "$GDBX" "$ELF" > "$TRABAJO/gdb-icount.log" 2>&1 || true
sleep 3
kill "$QPID" 2>/dev/null || true
grep -E "^(PQ|FIN)" "$TRABAJO/gdb-icount.log"
grep -a -E "Inference done|STACK" "$TRABAJO/qemu.log" || true
