r"""Genera los 11 contratos de ColabNAS, Wake Vision y Nano-U en `lab/modelos/`.

Uso, desde lab/:  ..\..\.lab-venv\Scripts\python.exe herramientas/generar_contratos_wv_nanou.py

Forma, dtype, escala, punto cero, bytes y SHA-256 se leen del propio `.tflite` (TF 2.15.1 en
`.tflite-venv`, a través de `ProcesoTFLite`); no se copian de ninguna otra fuente. El
preprocesado NO se deduce de la cuantización: sale del código de los autores (ver
`docs/lab/preprocesado-modelos.md`). Las cifras de validación en placa se leen de
`results/fases/fase1/fase1-3chan-placa/resumen.csv`.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from neuroyams_lab.fuentes import sha256_archivo  # noqa: E402
from neuroyams_lab.rutas import dir_modelos, raiz_neuroyams  # noqa: E402
from neuroyams_lab.tflite_host import ProcesoTFLite  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
WV = "Wake_Vision/model_zoo/"
TEST_PY = "upstream/Wake_Vision/model_zoo/test.py"   # commit bab1ce4 de Wake_Vision
EV = "scripts/vision/evaluar_nanou_tinyagri.py"

# id, nombre, familia, archivo, líneas del bloque de test.py (tamaño y color_mode)
WAKE = [
    ("colabnas-k2-c3", "ColabNAS k=2 c=3 (Wake Vision, wv_quality_k_2_c_3)", "ColabNAS", "wv_quality_k_2_c_3.tflite", "31-35"),
    ("colabnas-k4-c5", "ColabNAS k=4 c=5 (Wake Vision, wv_quality_k_4_c_5)", "ColabNAS", "wv_quality_k_4_c_5.tflite", "31-35"),
    ("colabnas-k8-c5", "ColabNAS k=8 c=5 (Wake Vision, wv_quality_k_8_c_5)", "ColabNAS", "wv_quality_k_8_c_5.tflite", "31-35"),
    ("wv-anas-benalla", "Wake Vision anas_benalla", "Wake Vision (zoo)", "wv_quality_anas_benalla.tflite", "45-47"),
    ("wv-apighetti", "Wake Vision apighetti (salida de 1 elemento)", "Wake Vision (zoo)", "wv_quality_apighetti.tflite", "53-55"),
    ("wv-benx13", "Wake Vision benx13", "Wake Vision (zoo)", "wv_quality_benx13.tflite", "57-59"),
    ("wv-mohammad-hallaq", "Wake Vision mohammad_hallaq", "Wake Vision (zoo)", "wv_quality_mohammad_hallaq.tflite", "49-51"),
    ("wv-samy", "Wake Vision samy", "Wake Vision (zoo)", "wv_quality_samy.tflite", "41-43"),
    ("wv-ymac", "Wake Vision ymac", "Wake Vision (zoo)", "wv_quality_ymac.tflite", "37-39"),
]
NANOU = [
    ("nanou-tinyagri", "Nano-U (entrenado en TinyAgri)", "Nano-U/models/TinyAgri/nanou.tflite"),
    ("nanou-botanicgarden", "Nano-U (entrenado en Botanic Garden)", "Nano-U/models/BotanicGarden/nanou.tflite"),
]


def resumen_placa() -> dict:
    ruta = REPO / "results/fases/fase1/fase1-3chan-placa/resumen.csv"
    with open(ruta, newline="", encoding="utf-8") as f:
        return {r["modelo"]: r for r in csv.DictReader(f)}


def validacion(id_: str, placa: dict) -> dict:
    r = placa[id_]
    v = {
        "estado": "numerica_validada_en_placa_con_firmware_de_medicion; lab_pendiente; semantica_pendiente",
        "numerica": {
            "por": "3chan", "pr": 79, "commit_integracion": "5d1a5c6",
            "firmware": "firmware de medición firmware/tflm-esp-nn-arena (no neuroyams-lab-fw-idf)",
            "registro": "results/fases/fase1/fase1-3chan-placa/ (resumen.csv, equivalencia.csv, procedencia.json)",
            "referencia": "TFLite 2.15.1 en host, BUILTIN_REF",
            "f1": {"casos_x_arena_x_arranque": int(r["f1_casos_x_arena_x_arranque"]),
                   "validos": int(r["f1_validos"]), "identicos": int(r["f1_identicos"]),
                   "arranques": int(r["arranques"]), "ciclos": int(r["ciclos"]),
                   "arena": r["arena_ubicacion"],
                   "fixtures_identicas": r["fixture_identicas"]},
            "resultado": "salida de la placa idéntica a la referencia en todos los casos de F1 (max_abs_dif 0)",
        },
        "lab": {"estado": "pendiente",
                "nota": "no validado con el firmware del LAB (neuroyams-lab-fw-idf): este modelo no está "
                        "embebido en él; la aplicación no puede ejecutarlo en el dispositivo hasta entonces"},
        "semantica": {"estado": "pendiente",
                      "nota": "requiere imágenes etiquetadas y el preprocesado de este contrato"},
        "por": "3chan (numérica, firmware de medición)", "referencia": None,
        "motor": "tflm-esp-nn", "tolerancia": "0 (byte a byte)",
    }
    if id_ == "nanou-tinyagri":
        v["numerica"]["exactitud_181_imagenes"] = {
            "imagenes": 181, "commits": ["e827eae", "29a0e61"],
            "registro": "results/fases/fase1/fase1-3chan-placa/nanou-tinyagri-181/",
            "resultado": "salidas de la placa idénticas byte a byte a BUILTIN_REF en todos los casos "
                         "(2172/2172 en el arranque 3, 29a0e61)"}
    return v


def base(id_, nombre, familia, ruta, g, ruta_abs):
    tens = {t["indice"]: t for t in g["tensores"]}
    ti, ts = tens[g["entradas"][0]], tens[g["salidas"][0]]
    return ti, ts, {"id": id_, "nombre": nombre, "familia": familia, "paper": None,
                    "ruta": "upstream/" + ruta, "sha256": sha256_archivo(ruta_abs)}


def numeros(t):
    n = 1
    for d in t["forma"]:
        n *= d
    return {"forma": t["forma"], "dtype": t["dtype"], "escala": t["escalas"][0],
            "punto_cero": t["puntos_cero"][0], "bytes": n}


def main():
    placa = resumen_placa()
    proc = ProcesoTFLite()
    try:
        for id_, nombre, familia, archivo, lineas in WAKE:
            ruta = WV + archivo
            ra = raiz_neuroyams() / "upstream" / ruta
            g = proc.cargar(ra)
            ti, ts, c = base(id_, nombre, familia, ruta, g, ra)
            c["bytes"] = ra.stat().st_size
            e = numeros(ti)
            h, w = e["forma"][1:3]
            e |= {
                "color": "RGB", "ajuste": "directo", "redimension": "bilineal_tf", "aritmetica": "float32",
                "conversion": "trunc_cuantizacion", "normalizacion": "x",
                "normalizacion_origen": f"{TEST_PY}: imagen RGB de 0..255 redimensionada con "
                                        "tf.image.resize bilineal (float, :65-74), luego image/escala + "
                                        "punto_cero y cast a uint8, que trunca (:87-90)",
                "estado_preprocesado": "evaluacion_oficial_del_zoo",
                "nivel_evidencia": {
                    "color": f"A (color_mode del bloque de {id_} en {TEST_PY}:{lineas})",
                    "redimension": f"A ({TEST_PY}:{lineas}: image_size {h}x{w}; :65-74: "
                                   "image_dataset_from_directory con tf.image.resize bilineal; en el "
                                   "script no se fija antialias). Es el preprocesado de EVALUACIÓN del zoo; "
                                   "el de entrenamiento no se ha consultado",
                    "recorte": "A (sin recorte: la redimensión no conserva la proporción)",
                    "normalizacion": "A (sin normalización: el tensor del modelo es 0..255 con escala 1)",
                    "conversion": f"A ({TEST_PY}:87-90; replicado en scripts/vision/evaluar_wake_vision.py, "
                                  "protocolo zoo)"},
                "convencion": "q = clip(trunc(x_float32 / escala + punto_cero), 0, 255), todo en float32"}
            sal = numeros(ts)
            n = ts["forma"][-1]
            ult = "SOFTMAX" in {o["op_name"] for o in (g["operadores"] or [])}
            if n == 1:
                sal |= {"tipo": "binaria_umbral", "softmax": False, "umbral": 0.5,
                        "regla": "p/255 >= 0,5 sobre el valor uint8 crudo, sin descuantizar "
                                 f"({TEST_PY}:99-100)",
                        "etiquetas_archivo": "lab/modelos/etiquetas/wake_vision_etiquetas.txt",
                        "indice_positivo": 1}
            else:
                sal |= {"tipo": "clasificacion", "softmax": ult,
                        "etiquetas_archivo": "lab/modelos/etiquetas/wake_vision_etiquetas.txt",
                        "indice_positivo": 1, "decision": f"argmax ({TEST_PY}:94-98)"}
            c |= {"entrada": e, "salida": sal, "validacion": validacion(id_, placa)}
            c["nota"] = ("Preprocesado del script de evaluación del zoo (nivel A para la evaluación). "
                         "Orden de etiquetas: persona = 1, ver etiquetas/PROCEDENCIA.md.")
            if id_ == "wv-anas-benalla":
                c["nota"] += (" test.py nombra este archivo «0_wv_quality_anas_benalla.tflite» (:47); "
                              "el archivo del zoo es wv_quality_anas_benalla.tflite.")
            c["nombre_dispositivo"] = id_
            guardar(c)
        for id_, nombre, ruta in NANOU:
            ra = raiz_neuroyams() / "upstream" / ruta
            g = proc.cargar(ra)
            ti, ts, c = base(id_, nombre, "Nano-U", ruta, g, ra)
            c["bytes"] = ra.stat().st_size
            e = numeros(ti)
            e |= {
                "color": "RGB", "ajuste": "directo", "redimension": "bilineal_pil", "aritmetica": "float32",
                "normalizacion_previa": "x/255", "normalizacion": "(x-0.5)/0.5",
                "normalizacion_origen": "src/nanou/fetch.py:183-200 (Pillow BILINEAR a 80x60, guardado uint8) "
                                        f"y {EV}:76-84 (cargar): /255, tf.image.resize a la misma forma "
                                        "(identidad) y (x-0,5)/0,5; cuantización :138",
                "estado_preprocesado": "evaluacion_oficial_replicada",
                "nivel_evidencia": {
                    "color": "A (decode_png channels=3; evaluar_nanou_tinyagri.py:77)",
                    "redimension": "A (upstream Nano-U db997ca, src/nanou/fetch.py:183-200: "
                                   "Image.resize((80, 60), BILINEAR) sobre RGB y guardado en PNG uint8; replicado "
                                   "en scripts/vision/descargar_tinyagri_nanou.py:149). El tf.image.resize "
                                   "posterior (evaluar_nanou_tinyagri.py:81) actúa sobre una imagen que ya es "
                                   "60x80 y es la identidad. Nano-U fija pillow~=12.3.0 (pyproject.toml:30) y el LAB "
                                   "usa Pillow 11.3.0. Verificado el 2026-12-07: desde las 181 imágenes "
                                   "originales de test de TinyAgri, el preprocesado del LAB da los mismos "
                                   "tensores INT8 que evaluar_nanou_tinyagri.py (0 valores distintos)",
                    "normalizacion": "A (:78 y :83; MEDIA y DESV 0,5 en :43-44; docs/model-analysis/"
                                     "fase1-nanou.md §5.1 cita src/nanou/data.py:250-266 y config/base.yaml:79-82)",
                    "conversion": "A (:138, np.round = redondeo al par; cita predictor.py:139-143)"},
                "convencion": "q = clip(rint(x_float32 / escala) + punto_cero, -128, 127), todo en float32"}
            sal = numeros(ts)
            sal |= {"tipo": "segmentacion", "softmax": False, "umbral_probabilidad": 0.5,
                    "regla_mascara": "q > punto_cero (equivale a sigmoide > 0,5)",
                    "etiquetas": ["fondo", "primer plano"],
                    "evidencia": f"A ({EV}:149, pred_entera = o > z_out; docs/model-analysis/fase1-nanou.md §5.1)"}
            c |= {"entrada": e, "salida": sal, "validacion": validacion(id_, placa)}
            c["nota"] = ("Máscara de 60x80; su significado semántico lo define el dataset de entrenamiento y "
                         "no se interpreta aquí. Preprocesado replicado del protocolo oficial (§5.1 de "
                         "fase1-nanou.md).")
            c["nombre_dispositivo"] = id_
            guardar(c)
    finally:
        proc.cerrar()


def guardar(c):
    p = dir_modelos() / f"{c['id']}.json"
    p.write_text(json.dumps(c, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("escrito", p.name)


if __name__ == "__main__":
    main()
