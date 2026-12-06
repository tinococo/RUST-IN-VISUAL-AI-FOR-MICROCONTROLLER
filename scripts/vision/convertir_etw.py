"""Convierte el volcado de texto de una traza ETW (`xperf -a dumper -stacktimeshifting`) al
formato de `firmware/muestreador-cpu` para reutilizar la simbolización y la atribución.

La traza se graba con el registrador del kernel (requiere administrador):
    xperf -setprofint 2500 cached
    xperf -on PROC_THREAD+LOADER+PROFILE -stackwalk Profile -f kernel.etl
    <ejecución>
    xperf -d traza.etl
    xperf -i traza.etl -o volcado.txt -a dumper -stacktimeshifting

Solo se conservan las muestras (`SampledProfile`) del proceso indicado y de su hilo con más
muestras. Cada pila se escribe de la hoja a la raíz como `modulo!rva`, restando 1 a las
direcciones de retorno (marcos no hoja), igual que el muestreador. Los marcos del kernel de
Windows aparecen con su módulo (p. ej. `ntoskrnl.exe`). La columna del tiempo detenido es 0:
el muestreo ETW lo hace la interrupción del temporizador, sin suspender el hilo.

Si la traza incluye VIRT_ALLOC, escribe además <muestras>-memoria.tsv con cada VirtualAlloc y
VirtualFree del proceso y si cae dentro de la ventana de inferencias medidas (delimitada por las
pausas de 100 ms de bucle_inferencia). Son eventos exactos, no muestras.

Uso: python -I scripts/vision/convertir_etw.py <volcado.txt> <nombre_proceso> <muestras.tsv>
"""
import bisect
import collections
import re
import sys

PROC = re.compile(r"^\s*(.+?) \(\s*(\d+)\)$")


def campos(linea):
    return [c.strip() for c in linea.split(",")]


def main():
    volcado, nombre, salida = sys.argv[1:4]
    imagenes = collections.defaultdict(list)  # pid -> [(base, fin, modulo)]
    muestras = []  # (t, tid, [direcciones])
    memoria = []  # (t, tipo, base, tamaño, flags) de VirtualAlloc/VirtualFree del proceso
    pid_obj = None
    actual = None
    with open(volcado, encoding="utf-8", errors="replace") as fh:
        for l in fh:
            s = l.lstrip()
            if s.startswith(("I-DCStart,", "I-Start,", "I-DCEnd,")):
                c = campos(l)
                if not c[1].isdigit():
                    continue
                m = PROC.match(c[2])
                pid = int(m.group(2)) if m else -1
                ruta = c[8].strip('"')
                imagenes[pid].append((int(c[3], 16), int(c[4], 16), ruta.split("\\")[-1]))
            elif s.startswith(("VirtualAlloc,", "VirtualFree,")) and pid_obj is not None:
                c = campos(l)
                if c[1].isdigit():
                    m = PROC.match(c[2])
                    if m and int(m.group(2)) == pid_obj:
                        memoria.append((int(c[1]), c[0], c[3], int(c[4], 16) - int(c[3], 16), c[5].strip()))
            elif s.startswith("SampledProfile,"):
                c = campos(l)
                if not c[1].isdigit():
                    continue
                m = PROC.match(c[2])
                actual = None
                if m and m.group(1) == nombre:
                    if pid_obj is None:
                        pid_obj = int(m.group(2))
                    if int(m.group(2)) == pid_obj:
                        actual = (int(c[1]), int(c[3]), [int(c[4], 16)])
                        muestras.append(actual)
            elif s.startswith("Stack,") and actual is not None:
                c = campos(l)
                if c[1].isdigit() and int(c[1]) == actual[0] and int(c[2]) == actual[1]:
                    n = int(c[3])
                    if n > 1:  # el marco 1 es el contador de programa ya registrado
                        actual[2].append(int(c[4], 16))
    hilos = collections.Counter(t for _, t, _ in muestras)
    hilo = hilos.most_common(1)[0][0]
    # Imágenes del proceso más las del sistema (pid 0: kernel y controladores).
    tabla = sorted(set(imagenes[pid_obj]) | set(imagenes[0]))
    bases = [b for b, _, _ in tabla]

    def marco(dir_):
        i = bisect.bisect_right(bases, dir_) - 1
        if i >= 0 and dir_ < tabla[i][1]:
            return f"{tabla[i][2]}!{dir_ - tabla[i][0]:x}"
        return None

    n_out = 0
    with open(salida, "w", encoding="utf-8") as fh:
        fh.write(f"# origen=ETW pid={pid_obj} hilo={hilo} hilos_con_muestras={len(hilos)} "
                 f"muestras_proceso={len(muestras)}\n")
        for t, tid, dirs in muestras:
            if tid != hilo:
                continue
            pila = []
            for k, d in enumerate(dirs):
                f = marco(d if k == 0 else d - 1)
                if f is None:
                    break
                pila.append(f)
            fh.write(f"{t * 1000}\t0\t{';'.join(pila)}\n")  # xperf da µs; se escribe en ns
            n_out += 1
        fh.write(f"# muestras={n_out} hilo={hilo}\n")
    # Ventana de las inferencias medidas: entre los dos huecos de ≥ 80 ms sin muestras del hilo
    # principal que dejan las pausas de bucle_inferencia (100 ms antes y después del bucle).
    ts = sorted(t for t, tid, _ in muestras if tid == hilo)
    huecos = [(a, b) for a, b in zip(ts, ts[1:]) if b - a >= 80_000]
    ventana = (huecos[-2][1], huecos[-1][0]) if len(huecos) >= 2 else None
    with open(salida.rsplit(".", 1)[0] + "-memoria.tsv", "w", encoding="utf-8") as fh:
        fh.write(f"# ventana_us={ventana} huecos={len(huecos)}\n")
        fh.write("t_us\tevento\tbase\ttamano\tflags\ten_ventana\n")
        for t, tipo, b, tam, fl in memoria:
            dentro = int(ventana is not None and ventana[0] <= t <= ventana[1])
            fh.write(f"{t}\t{tipo}\t{b}\t{tam}\t{fl}\t{dentro}\n")
    if ventana:
        n_va = sum(1 for t, tp, *_ in memoria if tp == "VirtualAlloc" and ventana[0] <= t <= ventana[1])
        n_vf = sum(1 for t, tp, *_ in memoria if tp == "VirtualFree" and ventana[0] <= t <= ventana[1])
        print(f"ventana={ventana} VirtualAlloc={n_va} VirtualFree={n_vf} (en la ventana)")
    print(f"pid={pid_obj} hilo={hilo} muestras_hilo={n_out} de {len(muestras)}; hilos={dict(hilos.most_common(4))}")


if __name__ == "__main__":
    main()
