"""Predicciones para la medición en el ESP32-S3 de los modelos de 3chan (Fase I).

Uso (cualquier Python 3 con la biblioteca estándar):
    python -I scripts/vision/predicciones_fase1_3chan.py

Se escribe ANTES de medir, como exige el protocolo del PR #71. Une, por modelo:
- la arena predicha: head por caché (PR #59, arena-por-modelo.csv) y cola
  persistente, requisito final y arena mínima (PR #64, arena-minima-por-modelo.csv);
- la clase de ruta de ESP-NN por fracción de MAC (PR #61, rutas-por-capa.csv), con
  la fracción de MAC que se ejecuta en C escalar.

Los modelos mbv2-w035-r144, mobilenetv2-wv y nanou-* ya estaban en los CSV de
main. ColabNAS y Wake Vision (comunidad) se calcularon con los mismos scripts y la
opción --modelos, en results/fases/fase1/fase1-3chan/.

No predice latencias: el despacho es una lectura estática del código y no da
ciclos. La única predicción de tiempo es ordinal (véase la columna nota).

Salida: results/fases/fase1/fase1-3chan/predicciones-placa.csv
"""
import csv
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
F1 = RAIZ / "results/fases/fase1/fase1-3chan"
DESTINO = F1 / "predicciones-placa.csv"
# Arena estática del firmware de medición (firmware/tflm-esp-nn-arena, NY_ARENA_BYTES).
ARENA_ESTATICA_B = 245760

MAIN = ["mobilenetv2-wv", "mbv2-w035-r144", "nanou-botanicgarden", "nanou-tinyagri"]
NUEVOS = ["colabnas-k2-c3", "colabnas-k4-c5", "colabnas-k8-c5", "wv-anas-benalla", "wv-apighetti",
          "wv-benx13", "wv-cezar", "wv-mohammad-hallaq", "wv-samy", "wv-ymac"]


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return {r["modelo"]: r for r in csv.DictReader(f)} if "rutas-por-capa" not in str(ruta) \
            else list(csv.DictReader(f))


def fuentes(m):
    base = RAIZ / "results" if m in MAIN else F1
    return (base / "arena-tflm-esp-nn/arena-por-modelo.csv",
            base / "arena-tflm-persistente/arena-minima-por-modelo.csv",
            base / "kernels-esp-nn/rutas-por-capa.csv")


def clases(filas, m):
    tot, por_clase, esc = 0.0, defaultdict(float), 0.0
    for r in filas:
        if r["modelo"] != m or r["paso"] == "TOTAL" or not r["MAC"]:
            continue
        mac = float(r["MAC"])
        tot += mac
        por_clase[r["clase"]] += mac
        esc += mac * float(r["fraccion_mac_c_escalar"] or 0)
    return tot, {k: v / tot for k, v in por_clase.items()}, esc / tot


def principal():
    filas = []
    for m in MAIN + NUEVOS:
        f59, f64, frutas = fuentes(m)
        a59, a64 = leer(f59)[m], leer(f64)[m]
        mac, por_clase, frac_esc = clases(leer(frutas), m)
        req = int(a64["requisito_final_B"])
        filas.append(dict(
            modelo=m, sha256=a64["sha256"],
            pred_arena_used_bytes_B=req,
            pred_arena_minima_B=a64["arena_minima_estimada_B"],
            pred_cola_final_B=a64["cola_persistente_final_B"],
            pred_head_cache64K_B=a59["arena_greedy_64K_B"],
            pred_head_cache32K_B=a59["arena_greedy_32K_B"],
            pred_head_ansi_c_B=a59["arena_greedy_sin_scratch_B"],
            scratch_max_64K_B=a59["scratch_max_64K_B"],
            fase_limitante=a64["fase_limitante"],
            dominio_validacion=("extrapolación: método validado al byte en 3 modelos INT8 (#68); este modelo, sin medir"
                                + ("; interfaz UINT8 con QUANTIZE, fuera del dominio validado"
                                   if m.startswith(("colabnas", "wv-", "mobilenetv2-wv")) else "")),
            cabe_en_arena_estatica=("sí" if req <= ARENA_ESTATICA_B else "no: arena en PSRAM"),
            MAC_conv_dw_add=int(mac),
            frac_MAC_SIMD_asm=round(por_clase.get("SIMD/asm", 0.0), 3),
            frac_MAC_mixto=round(por_clase.get("mixto SIMD + C escalar", 0.0), 3),
            frac_MAC_C_generico=round(por_clase.get("C genérico", 0.0), 3),
            frac_MAC_C_escalar=round(frac_esc, 3),
            fuente=("main: #59, #64 y #61" if m in MAIN else "results/fases/fase1/fase1-3chan (mismos scripts, --modelos)"),
            nota=("predicción al byte de requisito_final_B, head 64K, cola y arena mínima; ordinal: a igual "
                  "MAC, más frac_MAC_C_escalar implica menos MAC por ciclo; sin predicción de ciclos absolutos"),
        ))
    with open(DESTINO, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    for r in filas:
        print(f'{r["modelo"]:20s} arena={r["pred_arena_used_bytes_B"]:>7} {r["cabe_en_arena_estatica"]:20s} '
              f'C_escalar={r["frac_MAC_C_escalar"]}')


if __name__ == "__main__":
    principal()
