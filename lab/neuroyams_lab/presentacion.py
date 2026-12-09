"""Lógica de presentación sin Qt: selección de modelos, métricas del dispositivo y comparación.

Todas las funciones son puras (salvo `comparar_con_host`, que ejecuta el motor recibido) para
poder probarlas sin interfaz. Nunca se inventan ni estiman valores: lo que el dispositivo no
informa se presenta como «no disponible».
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .comparacion import clasificar, comparar

NO_DISPONIBLE = "no disponible"
FUENTE_MEDIDA = "medido en el dispositivo (CCOUNT)"
FUENTE_SINTETICA = "valores sintéticos del simulador (no son una medición)"
NOTA_PERFILADOR = "con perfilador: no comparable con benchmark"
AVISO_HIPOTESIS = "preprocesado en hipótesis (no confirmado por el autor del modelo)"


# ---------------------------------------------------------------- selección de modelos
@dataclass(frozen=True)
class OpcionModelo:
    contrato: object
    sha_dispositivo: str | None
    coincide: bool

    @property
    def texto_sha(self) -> str:
        return ("SHA-256 coincide con el dispositivo" if self.coincide
                else "SHA-256 NO coincide con el dispositivo")


def motor_es_neuronal(identidad: dict | None, motor: str) -> bool:
    """True si `motor` figura como `neuronal` en `identidad.motores`."""
    return any(m.get("nombre") == motor and m.get("tipo") == "neuronal"
               for m in (identidad or {}).get("motores", []))


def opciones_modelos(registro, identidad: dict | None, motor: str) -> list[OpcionModelo]:
    """Contratos cuyo `id_dispositivo` está en `identidad.modelos` para ese motor neuronal."""
    en_disp = {m.get("nombre"): m.get("sha256") for m in (identidad or {}).get("modelos", [])
               if m.get("motor") == motor}
    return [OpcionModelo(c, en_disp[c.id_dispositivo], en_disp[c.id_dispositivo] == c.sha256)
            for c in registro if c.id_dispositivo in en_disp]


# ---------------------------------------------------------------- clasificación
def aviso_preprocesado(contrato) -> str | None:
    if contrato is not None and contrato.entrada.get("estado_preprocesado") == "hipotesis":
        return AVISO_HIPOTESIS
    return None


def filas_clasificacion(salida, contrato, k: int = 5) -> list[dict]:
    """Top-k de `clasificar`; lista vacía si el contrato no es de clasificación o no encaja."""
    if salida is None or contrato is None or contrato.salida.get("tipo") != "clasificacion":
        return []
    forma = contrato.salida.get("forma")
    if forma and int(np.prod(forma)) != np.asarray(salida).size:
        return []
    return clasificar(salida, contrato, k)


# ---------------------------------------------------------------- salida binaria con umbral
UMBRAL_BINARIA = 0.5


def decision_binaria(salida, contrato) -> dict | None:
    """Tipo `binaria_umbral` (una sola salida): `p = q/255` sobre el valor crudo y umbral 0,5.

    Es la regla del `test.py` de Wake Vision (`pred / 255. >= .5`, líneas 99-100): no
    descuantiza, así que `p` no es necesariamente una probabilidad calibrada.
    """
    if salida is None or contrato is None or contrato.salida.get("tipo") != "binaria_umbral":
        return None
    v = np.asarray(salida).reshape(-1)
    if v.size != 1:
        return None
    umbral = float(contrato.salida.get("umbral", UMBRAL_BINARIA))
    p = float(v[0]) / 255.0
    idx = 1 if p >= umbral else 0
    etq = contrato.salida.get("etiquetas") or ["clase 0", "clase 1"]
    return {"q": int(v[0]), "probabilidad": p, "umbral": umbral, "indice": idx, "etiqueta": etq[idx],
            "regla": "p = q/255 sobre el valor uint8 crudo; decisión p >= umbral"}


# ---------------------------------------------------------------- segmentación
def mascara_segmentacion(salida, contrato) -> np.ndarray | None:
    """Máscara booleana HxW: `q > punto_cero` (sigmoide > 0,5), como `predictor.py` de Nano-U."""
    if salida is None or contrato is None or contrato.salida.get("tipo") != "segmentacion":
        return None
    a = np.asarray(salida)
    forma = contrato.salida.get("forma")
    if forma and list(a.shape) != list(forma):
        return None
    return (a.reshape(a.shape[-3:-1] if a.ndim >= 3 else a.shape).astype(np.int32)
            > int(contrato.salida["punto_cero"]))


def resumen_segmentacion(salida, contrato) -> dict | None:
    m = mascara_segmentacion(salida, contrato)
    if m is None:
        return None
    n = int(m.sum())
    return {"alto": int(m.shape[0]), "ancho": int(m.shape[1]), "primer_plano_pixeles": n,
            "pixeles": int(m.size), "porcentaje_primer_plano": 100.0 * n / m.size,
            "regla": contrato.salida.get("regla_mascara", "q > punto_cero")}


def superponer_mascara(imagen: np.ndarray, mascara: np.ndarray, alfa: float = 0.5,
                       lado_max: int = 320, color=(255, 0, 0)) -> np.ndarray:
    """Imagen original reescalada a la proporción de la máscara, con la máscara encima.

    La imagen se reduce con `INTER_AREA` al tamaño de la máscara (solo para mostrar) y se
    amplía por un factor entero; la máscara se amplía por vecino más cercano para conservar
    sus píxeles. `imagen` es RGB uint8.
    """
    h, w = mascara.shape
    k = max(1, lado_max // max(h, w))
    base = cv2.resize(np.ascontiguousarray(imagen), (w * k, h * k),
                      interpolation=cv2.INTER_AREA if imagen.shape[0] > h * k else cv2.INTER_LINEAR)
    m = np.repeat(np.repeat(mascara, k, axis=0), k, axis=1)
    out = base.astype(np.float32)
    out[m] = (1 - alfa) * out[m] + alfa * np.array(color, np.float32)
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def lineas_segmentacion(r: dict | None) -> list[str]:
    if r is None:
        return ["Sin segmentación."]
    return [f"Máscara {r['alto']}×{r['ancho']} · primer plano: {r['primer_plano_pixeles']} de "
            f"{r['pixeles']} píxeles ({r['porcentaje_primer_plano']:.2f} %)",
            f"Regla: {r['regla']}",
            "El significado semántico del primer plano lo define el dataset de entrenamiento; "
            "no se interpreta aquí."]


# ---------------------------------------------------------------- resumen para el modo continuo
def resumen_salida(salida, contrato) -> dict:
    """Resumen corto y serializable de una salida, según el tipo del contrato.

    `texto` es lo que se superpone al cuadro; los campos numéricos van al CSV del modo continuo.
    """
    if salida is None or contrato is None:
        return {"tipo": "tensor", "texto": "sin modelo: tensor tal cual" if contrato is None else "sin salida"}
    tipo = contrato.salida.get("tipo")
    if tipo == "segmentacion":
        r = resumen_segmentacion(salida, contrato)
        if r:
            return {"tipo": tipo, "texto": f"primer plano {r['porcentaje_primer_plano']:.1f} %",
                    "porcentaje_primer_plano": r["porcentaje_primer_plano"]}
    elif tipo == "binaria_umbral":
        d = decision_binaria(salida, contrato)
        if d:
            return {"tipo": tipo, "texto": f"{d['etiqueta']} p={d['probabilidad']:.3f} (umbral {d['umbral']})",
                    "etiqueta": d["etiqueta"], "probabilidad": d["probabilidad"]}
    elif tipo == "clasificacion":
        f = filas_clasificacion(salida, contrato, 1)
        if f:
            return {"tipo": tipo, "texto": f"{f[0]['etiqueta']} p={f[0]['probabilidad']:.3f}",
                    "etiqueta": f[0]["etiqueta"], "probabilidad": f[0]["probabilidad"]}
    return {"tipo": tipo or "tensor", "texto": f"tensor {np.asarray(salida).dtype}{list(np.shape(salida))}"}


# ---------------------------------------------------------------- métricas del dispositivo
def _estadisticas(valores) -> dict | None:
    if not valores:
        return None
    a = np.asarray(valores, np.float64)
    return {"mediana": float(np.median(a)), "min": float(a.min()), "max": float(a.max()), "n": int(a.size)}


def _a_us(est: dict | None, cpu_mhz) -> dict | None:
    if est is None or not cpu_mhz:
        return None
    return {k: (v / cpu_mhz if k != "n" else v) for k, v in est.items()}


def _numero_operadores(res, preparado: dict | None):
    op = (preparado or {}).get("operadores")
    if isinstance(op, (list, tuple)):
        return len(op)
    if isinstance(op, int):
        return op
    return len(res.por_operador) if res.por_operador else None


def metricas_dispositivo(res, identidad: dict | None, modo: str) -> dict:
    """Métricas del `ResultadoMotor` de un dispositivo. Los campos ausentes valen `None`."""
    cpu = (identidad or {}).get("cpu_mhz")
    ciclos_invoke = _estadisticas((res.extra or {}).get("ciclos_motor"))
    memoria = res.memoria or {}
    claves = ("sram_libre", "psram_libre", "arena_total", "arena_bytes", "scratch_bytes", "persistente_bytes",
              "pila_bytes")
    sintetico = bool(res.sintetico) or res.origen == "simulador"
    return {"fuente": FUENTE_SINTETICA if sintetico else FUENTE_MEDIDA, "sintetico": sintetico,
            "cpu_mhz": cpu, "modo": modo,
            "invoke_ciclos": ciclos_invoke, "invoke_us": _a_us(ciclos_invoke, cpu),
            "llamada_ciclos": _estadisticas(res.ciclos),
            "memoria": {k: memoria.get(k) for k in claves},
            "operadores": _numero_operadores(res, (res.extra or {}).get("preparado"))}


def _est_texto(est: dict | None, unidad: str, dec: int = 0) -> str:
    if est is None:
        return NO_DISPONIBLE
    f = f"{{:.{dec}f}}"
    t = f"mediana {f.format(est['mediana'])} {unidad}"
    if est["n"] > 1:
        t += f" (mín {f.format(est['min'])}, máx {f.format(est['max'])}, {est['n']} repeticiones)"
    return t


def _bytes(v) -> str:
    return NO_DISPONIBLE if v is None else f"{int(v)} B"


def lineas_metricas(m: dict) -> list[str]:
    """Texto de las métricas, una magnitud por línea."""
    mem = m["memoria"]
    arena = (NO_DISPONIBLE if mem["arena_bytes"] is None or mem["arena_total"] is None
             else f"{int(mem['arena_bytes'])} / {int(mem['arena_total'])} B")
    cpu = m["cpu_mhz"]
    return [f"Fuente de las métricas: {m['fuente']}",
            f"Modo: {m['modo']}",
            f"Reloj de la CPU: {NO_DISPONIBLE if not cpu else f'{cpu} MHz'}",
            f"Invoke() en ciclos: {_est_texto(m['invoke_ciclos'], 'ciclos')}",
            f"Invoke() en µs (ciclos / MHz): {_est_texto(m['invoke_us'], 'µs', 1)}",
            f"Llamada completa del motor, en ciclos: {_est_texto(m['llamada_ciclos'], 'ciclos')}",
            f"Arena usada / total: {arena}",
            f"Scratch: {_bytes(mem['scratch_bytes'])} · persistente: {_bytes(mem['persistente_bytes'])}",
            f"Pila máxima del motor: {_bytes(mem.get('pila_bytes'))}",
            f"SRAM libre: {_bytes(mem['sram_libre'])} · PSRAM libre: {_bytes(mem['psram_libre'])}",
            f"Operadores: {NO_DISPONIBLE if m['operadores'] is None else m['operadores']}"]


def filas_por_operador(por_operador: list[dict] | None) -> list[dict]:
    """Filas `{indice, operador, ciclos, porcentaje}`; el porcentaje es sobre la suma de ciclos."""
    if not por_operador:
        return []
    suma = sum(int(o["ciclos"]) for o in por_operador if o.get("ciclos") is not None)
    return [{"indice": o.get("indice"), "operador": o.get("operador"), "ciclos": o.get("ciclos"),
             "porcentaje": (100.0 * o["ciclos"] / suma) if suma and o.get("ciclos") is not None else None}
            for o in por_operador]


# ---------------------------------------------------------------- comparación con el host
def comparar_con_host(host, x: np.ndarray, salida_dispositivo, contrato) -> dict:
    """Ejecuta el mismo tensor `x` en el motor de host y devuelve el resultado de `comparar()`.

    Los tiempos del host se descartan a propósito: no son comparables con los del dispositivo.
    """
    r = host.inferir(x, "observacion")
    return comparar(salida_dispositivo, r.salida, contrato)


def lineas_comparacion(c: dict | None) -> list[str]:
    if c is None:
        return ["Comparación con el host no solicitada."]
    if "error" in c:
        return [f"No se pudo comparar con el host: {c['error']}"]
    if "motivo" in c:
        return [f"Idéntica: no ({c['motivo']})"]
    L = [f"Idéntica (byte a byte sobre el tensor cuantizado): {'sí' if c['identica'] else 'no'}",
         f"Elementos distintos: {c['elementos_distintos']} de {c['elementos']}",
         f"Diferencia máxima |dispositivo - host| en q: {c['max_abs_dif_q']}"]
    if "top1_dispositivo" in c:
        L.append(f"Top-1 dispositivo: {c['top1_dispositivo']} · host: {c['top1_host']} "
                 f"({'coinciden' if c['top1_igual'] else 'difieren'})")
    L.append("Los tiempos del host no se muestran: no son comparables con los del dispositivo.")
    return L


# ---------------------------------------------------------------- registro
def analisis_resultado(res, x, contrato, identidad: dict | None, modo: str, host=None) -> dict:
    """Todo lo presentable de un resultado; es serializable en JSON (va al manifiesto)."""
    es_disp = identidad is not None
    comp = None
    if host is not None and es_disp and contrato is not None and res.salida is not None:
        try:
            comp = comparar_con_host(host, x, res.salida, contrato)
        except Exception as e:  # noqa: BLE001 - se informa al usuario, la ejecución no se pierde
            comp = {"error": f"{type(e).__name__}: {e}"}
    return {"clasificacion": filas_clasificacion(res.salida, contrato),
            "binaria": decision_binaria(res.salida, contrato),
            "segmentacion": resumen_segmentacion(res.salida, contrato),
            "aviso_preprocesado": aviso_preprocesado(contrato),
            "metricas_dispositivo": metricas_dispositivo(res, identidad, modo) if es_disp else None,
            "por_operador": filas_por_operador(res.por_operador) if es_disp else [],
            "comparacion_host": comp}
