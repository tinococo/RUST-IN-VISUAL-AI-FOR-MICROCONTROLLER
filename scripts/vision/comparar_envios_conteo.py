"""Compara los registros GUI del envío reducido y completo en la ESP32-S3."""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path


MODELOS = ("swift-yolo-person-192", "tinyengine-detection")
MODOS = ("reducido", "completo")
INDICES = (0, 310, 610)


def leer_registros(raiz: Path) -> dict[tuple[str, str, int], dict]:
    registros = {}
    for modelo, prefijo in ((MODELOS[0], "swift"), (MODELOS[1], "tinyengine")):
        for modo in MODOS:
            ruta = raiz / f"{prefijo}-{modo}" / "verificacion-gui.json"
            filas = json.loads(ruta.read_text(encoding="utf-8"))
            if [f["resultado"]["indice"] for f in filas] != list(INDICES):
                raise ValueError(f"Índices inesperados en {ruta}")
            for fila in filas:
                r = fila["resultado"]
                if r.get("origen") != "esp32s3" or r.get("modelo") != modelo:
                    raise ValueError(f"Resultado sin procedencia o modelo esperado en {ruta}")
                if r.get("modo_envio") != modo:
                    raise ValueError(f"Modo de envío inesperado en {ruta}")
                ancho, alto = r.get("ancho_enviado"), r.get("alto_enviado")
                if modo == "completo":
                    dimensiones = (1920, 1080)
                elif modelo == MODELOS[0]:
                    dimensiones = (192, 192)
                else:
                    dimensiones = (160, 128)
                if (ancho, alto) != dimensiones or (r.get("ancho"), r.get("alto")) != (1920, 1080):
                    raise ValueError(f"Dimensiones enviadas inesperadas en {ruta}")
                if not isinstance(r.get("crc32_entrada_modelo"), int):
                    raise ValueError(f"Falta crc32_entrada_modelo en {ruta}")
                registros[(modelo, modo, r["indice"])] = r
    return registros


def principal() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directorio", type=Path)
    args = parser.parse_args()
    registros = leer_registros(args.directorio)
    filas_csv = []
    resumen = {"casos": 0, "crc_iguales": 0, "conteos_iguales": 0, "modelos": {}}

    for modelo in MODELOS:
        filas_modelo = []
        for indice in INDICES:
            red = registros[(modelo, "reducido", indice)]
            completo = registros[(modelo, "completo", indice)]
            crc_igual = red["crc32_entrada_modelo"] == completo["crc32_entrada_modelo"]
            conteo_igual = red["personas"] == completo["personas"]
            salidas_iguales = red["salidas_sha256"] == completo["salidas_sha256"]
            rgb_igual = red["rgb_sha256"] == completo["rgb_sha256"]
            if not crc_igual:
                raise ValueError(f"CRC distinto para {modelo}, cuadro {indice}")
            if not conteo_igual:
                raise ValueError(f"Conteo distinto para {modelo}, cuadro {indice}")
            if not salidas_iguales or not rgb_igual:
                raise ValueError(f"RGB original o salidas distintas para {modelo}, cuadro {indice}")
            cajas_red = red["cajas"]
            cajas_completas = completo["cajas"]
            if len(cajas_red) != len(cajas_completas):
                raise ValueError(f"Cantidad de cajas distinta para {modelo}, cuadro {indice}")
            max_dif_cajas = max(
                (abs(a - b) for caja_a, caja_b in zip(cajas_red, cajas_completas)
                 for a, b in zip(caja_a, caja_b)),
                default=0.0,
            )
            reducido_ms = red["total_host_ms"]
            completo_ms = completo["total_host_ms"]
            fila = {
                "modelo": modelo,
                "cuadro": indice,
                "crc32_reducido": red["crc32_entrada_modelo"],
                "crc32_completo": completo["crc32_entrada_modelo"],
                "crc_igual": crc_igual,
                "rgb_original_igual": rgb_igual,
                "salidas_sha256_iguales": salidas_iguales,
                "max_diferencia_cajas": max_dif_cajas,
                "personas_reducido": red["personas"],
                "personas_completo": completo["personas"],
                "conteo_igual": conteo_igual,
                "bytes_enviados_reducido": red["ancho_enviado"] * red["alto_enviado"] * 3,
                "bytes_enviados_completo": completo["ancho_enviado"] * completo["alto_enviado"] * 3,
                "total_host_reducido_ms": round(reducido_ms, 3),
                "total_host_completo_ms": round(completo_ms, 3),
                "fps_reducido": round(1000 / reducido_ms, 4),
                "fps_completo": round(1000 / completo_ms, 4),
                "inferencia_reducido_ms": round(red["inferencia_us"] / 1000, 3),
                "preprocesado_placa_reducido_ms": round(red["preprocesado_us"] / 1000, 3),
                "preprocesado_placa_completo_ms": round(completo["preprocesado_us"] / 1000, 3),
                "reduccion_pc_ms": round(red["reduccion_pc_ms"], 3),
            }
            filas_csv.append(fila)
            filas_modelo.append(fila)

        resumen["modelos"][modelo] = {
            "crc_iguales_de": len(filas_modelo),
            "conteos": [f["personas_reducido"] for f in filas_modelo],
            "fps_total_host_reducido_mediana": round(
                sorted(f["fps_reducido"] for f in filas_modelo)[1], 4
            ),
            "fps_total_host_completo_mediana": round(
                sorted(f["fps_completo"] for f in filas_modelo)[1], 4
            ),
            "total_host_reducido_ms_mediana": round(
                sorted(f["total_host_reducido_ms"] for f in filas_modelo)[1], 3
            ),
            "total_host_completo_ms_mediana": round(
                sorted(f["total_host_completo_ms"] for f in filas_modelo)[1], 3
            ),
        }

    resumen["casos"] = len(filas_csv)
    resumen["crc_iguales"] = sum(f["crc_igual"] for f in filas_csv)
    resumen["conteos_iguales"] = sum(f["conteo_igual"] for f in filas_csv)
    resumen["rgb_original_igual"] = all(f["rgb_original_igual"] for f in filas_csv)
    resumen["salidas_sha256_iguales"] = all(f["salidas_sha256_iguales"] for f in filas_csv)
    resumen["max_diferencia_cajas"] = max(f["max_diferencia_cajas"] for f in filas_csv)
    continuo = {}
    for modelo, prefijo in ((MODELOS[0], "swift"), (MODELOS[1], "tinyengine")):
        ruta = args.directorio / f"continuo-{prefijo}-reducido" / "continuo.json"
        if not ruta.is_file():
            continue
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        registros = datos["resultados"]
        indices = [r["indice"] for r in registros]
        if datos.get("estado") != "completado" or len(registros) != datos["cuadros_video"]:
            raise ValueError(f"La reproducción continua no completó todo el video para {modelo}")
        if indices != list(range(datos["cuadros_video"])):
            raise ValueError(f"Hay cuadros omitidos o repetidos en la reproducción de {modelo}")
        if datos.get("modelo") != modelo or datos.get("modo_envio") != "reducido":
            raise ValueError(f"Modelo o modo de reproducción continua inesperado para {modelo}")
        elapsed = datos.get("tiempo_total_s", 0)
        fuente_tiempo = "reloj_gui"
        if elapsed <= 0:
            externo = ruta.parent / "tiempo-proceso.json"
            if not externo.is_file():
                raise ValueError(f"Falta el tiempo de reproducción continua para {modelo}")
            elapsed = json.loads(externo.read_text(encoding="utf-8"))["duracion_s"]
            fuente_tiempo = "intervalo_proceso"
        continuo[modelo] = {
            "cuadros_video": datos["cuadros_video"],
            "cuadros_procesados": len(registros),
            "tiempo_total_s": elapsed,
            "fuente_tiempo": fuente_tiempo,
            "fps_continuo": round(len(registros) / elapsed, 5),
            "fps_suma_solicitudes": round(
                1000 * len(registros) / sum(r["total_host_ms"] for r in registros), 5
            ),
            "mediana_total_host_ms": round(
                statistics.median(r["total_host_ms"] for r in registros), 3
            ),
            "conteos": {
                str(n): sum(r["personas"] == n for r in registros)
                for n in sorted({r["personas"] for r in registros})
            },
        }
    if continuo:
        resumen["continuo_reducido"] = continuo
    destino_csv = args.directorio / "comparacion-envio.csv"
    with destino_csv.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas_csv[0]))
        escritor.writeheader()
        escritor.writerows(filas_csv)
    (args.directorio / "resumen-envio.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(resumen, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    principal()
