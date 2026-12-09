"""Reconstrucción analítica de las 18 configuraciones originales de TinyissimoYOLO (paper #14, arXiv:2307.05999v2).

No hay pesos ni código publicados de estas configuraciones. La arquitectura se toma de la Figura 1 del paper:
10 convoluciones 3×3 (la primera de 3×3 o 7×7) de 3→16→16→16→32→32→64→64→64→128→128 canales, ReLU,
max-pool 2×2 s2 después de las convoluciones 1, 3, 5, 7 y 10 y una capa totalmente conectada a S×S×(B·5+C)
con S = 4 y B = 2. La nomenclatura es TY:C-k-R (clases, kernel de la primera capa, resolución de entrada).

Supuestos que se contrastan (no se dan por buenos): convoluciones con sesgo y BN con γ y β (3 parámetros por canal
además de los pesos), padding «same» y división entera de la resolución en los max-pool.

Uso: python -I scripts/vision/reconstruir_tinyissimo_original.py --salida results/modelos/reconstruccion-arquitecturas
"""
import argparse
import csv
from pathlib import Path

CANALES = [(3, 16), (16, 16), (16, 16), (16, 32), (32, 32), (32, 64), (64, 64), (64, 64), (64, 128), (128, 128)]
POOL_TRAS = {0, 2, 4, 6, 9}          # índices de las convoluciones seguidas de max-pool (Figura 1)
S, B = 4, 2

# Tabla 2 del paper: parámetros publicados. El texto extraído del PDF desplaza la columna del kernel una fila;
# las filas se asignan por el orden C, R, k = 3 antes de 7, que es el de la tabla.
PUBLICADO = {
    (3, 3, 88): 440_592, (3, 7, 88): 442_512, (3, 3, 112): 573_712, (3, 7, 112): 575_632,
    (3, 3, 224): 1_638_672, (3, 7, 224): 1_657_872, (10, 3, 88): 498_048, (10, 7, 88): 499_968,
    (10, 3, 112): 702_848, (10, 7, 112): 722_048, (10, 3, 224): 2_341_248, (10, 7, 224): 2_360_448,
    (20, 3, 88): 580_128, (20, 7, 88): 582_048, (20, 3, 112): 887_328, (20, 7, 112): 906_528,
    (20, 3, 224): 3_344_928, (20, 7, 224): 3_346_848,
}
# Cifras de rendimiento publicadas que permiten cruzar los MAC: ciclos × MAC/ciclo (Figuras 6 y 13, sección 5).
CRUCE_MAC = [
    ("TY:3-3-88", "un núcleo: 26 Mciclos × 1,25 MAC/ciclo (Figura 6)", 26e6 * 1.25, 0.5e6 * 1.25),
    ("TY:10-3-112", "un núcleo: 42 Mciclos × 1,29 MAC/ciclo (Figura 6)", 42e6 * 1.29, 0.5e6 * 1.29),
    ("TY:3-3-88", "acelerador: 785 kciclos × 41,22 MAC/ciclo (Figura 13)", 785e3 * 41.22, 0.5e3 * 41.22),
    ("TY:10-3-112", "acelerador: 3,46 ms × 370 MHz × 42,84 MAC/ciclo", 3.46e-3 * 370e6 * 42.84, 0.005e-3 * 370e6 * 42.84),
]


def capas(C, k, R):
    """Lista de capas con forma de entrada y salida, parámetros y MAC."""
    filas, h = [], R
    for i, (a, b) in enumerate(CANALES):
        kk = k if i == 0 else 3
        filas.append(dict(capa=f"conv{i + 1}", operador=f"CONV {kk}x{kk}", entrada=f"{h}x{h}x{a}", salida=f"{h}x{h}x{b}",
                          pesos=kk * kk * a * b, por_canal=3 * b, MAC=h * h * kk * kk * a * b,
                          bytes_entrada=h * h * a, bytes_salida=h * h * b))
        if i in POOL_TRAS:
            filas.append(dict(capa=f"pool{len([p for p in POOL_TRAS if p <= i])}", operador="MAXPOOL 2x2 s2",
                              entrada=f"{h}x{h}x{b}", salida=f"{h // 2}x{h // 2}x{b}", pesos=0, por_canal=0, MAC=0,
                              bytes_entrada=h * h * b, bytes_salida=(h // 2) ** 2 * b))
            h //= 2
    salida = S * S * (B * 5 + C)
    filas.append(dict(capa="fc", operador="FULLY_CONNECTED", entrada=f"{h}x{h}x128", salida=f"{S}x{S}x{B * 5 + C}",
                      pesos=h * h * 128 * salida, por_canal=salida, MAC=h * h * 128 * salida,
                      bytes_entrada=h * h * 128, bytes_salida=salida))
    return filas


def principal():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--salida", type=Path, required=True)
    a = p.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)
    resumen = []
    for (C, k, R), pub in PUBLICADO.items():
        cs = capas(C, k, R)
        par = sum(c["pesos"] + c["por_canal"] for c in cs)
        # Pico INT8 de activaciones sin reutilización dentro de una capa: entrada + salida de cada operador.
        pico = max(cs, key=lambda c: c["bytes_entrada"] + c["bytes_salida"])
        # Política alternativa: max-pool fusionado en la convolución anterior (la convolución escribe ya reducido).
        fus, previa = [], None
        for c in cs:
            if c["operador"].startswith("MAXPOOL"):
                fus[-1] = fus[-1][0], fus[-1][1] - previa["bytes_salida"] + c["bytes_salida"]
            else:
                fus.append((c["capa"], c["bytes_entrada"] + c["bytes_salida"]))
            previa = c
        pico_fus = max(fus, key=lambda x: x[1])
        resumen.append(dict(configuracion=f"TY:{C}-{k}-{R}", clases=C, kernel_primera=k, resolucion=R,
                            parametros=par, publicado=pub, diferencia=par - pub, MAC=sum(c["MAC"] for c in cs),
                            pico_in_out_B=pico["bytes_entrada"] + pico["bytes_salida"], operador_pico=pico["capa"],
                            pico_pool_fusionado_B=pico_fus[1], operador_pico_fusionado=pico_fus[0],
                            pesos_int8_B=sum(c["pesos"] for c in cs)))
        if (C, k, R) in ((3, 3, 88), (10, 3, 112)):
            with open(a.salida / f"tinyissimo-original-capas-TY{C}-{k}-{R}.csv", "w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(cs[0].keys()))
                w.writeheader()
                w.writerows(cs)
    with open(a.salida / "tinyissimo-original.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(resumen[0].keys()))
        w.writeheader()
        w.writerows(resumen)
    mac = {r["configuracion"]: r["MAC"] for r in resumen}
    with open(a.salida / "tinyissimo-original-cruce-mac.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["configuracion", "fuente", "MAC_derivado", "semiintervalo_redondeo", "MAC_reconstruido", "dentro"])
        for cfg, fuente, v, e in CRUCE_MAC:
            w.writerow([cfg, fuente, round(v), round(e), mac[cfg], abs(mac[cfg] - v) <= e])
    exactas = sum(r["diferencia"] == 0 for r in resumen)
    print(f"parámetros exactos: {exactas}/18")
    for r in resumen:
        print(r["configuracion"], r["parametros"], r["publicado"], r["diferencia"], f"{r['MAC'] / 1e6:.2f} M",
              r["pico_in_out_B"], r["operador_pico"], r["pico_pool_fusionado_B"], r["operador_pico_fusionado"])


if __name__ == "__main__":
    principal()
