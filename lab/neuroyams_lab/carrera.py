"""Carrera C++ contra Rust: el mismo tensor, un motor tras otro, en la misma placa (sin interfaz).

La placa ejecuta **un motor a la vez**. Para cada fotograma se preprocesa una sola vez y el mismo
tensor se envía a `tflm-esp-nn` (C++: TFLM + ESP-NN) y a `rust-optimizado` (Rust). Cada motor
devuelve su salida y `ciclos_motor`, los ciclos de CPU del `Invoke()` medidos por el dispositivo
con CCOUNT. De ahí salen las dos métricas principales:

- **tiempo de inferencia en placa** = `ciclos_motor / (cpu_mhz · 1000)` en ms, y los FPS que implica;
- **tiempo total con USB** (reloj del PC, `usb_host_ms`): se informa aparte y etiquetado, nunca se
  mezcla con el anterior ni se usa para el ritmo de la carrera.

Para que ningún motor se beneficie siempre del orden (caché, estado previo), el orden se alterna
por fotograma (C++→Rust, Rust→C++, …); además así hay una sola reconfiguración del dispositivo
por fotograma en lugar de dos.

Este módulo no importa Qt. La CLI es `python -m neuroyams_lab.carrera` (ver `principal`).
"""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np

from . import presentacion as pr
from .motores import MotorDispositivo
from .preprocesado import preprocesar, tensor_a_imagen

MOTOR_CPP = "tflm-esp-nn"
MOTOR_RUST = "rust-optimizado"
MOTORES = (MOTOR_CPP, MOTOR_RUST)
NOMBRE = {MOTOR_CPP: "C++ (TFLM + ESP-NN)", MOTOR_RUST: "Rust optimizado"}
NOTA_RITMO = ("Ritmo = tiempo de inferencia medido en la placa (ciclos del Invoke() / MHz de la CPU). "
              "No incluye el USB.")
NOTA_USB = "Tiempo total con USB: reloj del PC, incluye el envío del tensor y la devolución; no es inferencia."
MAX_CUADROS_DEFECTO = 100

COLUMNAS_CSV = ["indice", "orden", "ciclos_cpp", "ciclos_rust", "ms_cpp", "ms_rust", "usb_ms_cpp",
                "usb_ms_rust", "salida_cpp_hex", "salida_rust_hex", "identicas", "resultado_cpp",
                "resultado_rust", "sintetico"]


# ---------------------------------------------------------------- disponibilidad de motores
def motores_ofrecidos(identidad: dict | None, contrato) -> dict[str, str | None]:
    """Para cada motor de la carrera: `None` si está listo o el motivo por el que no lo está."""
    estado: dict[str, str | None] = {}
    for m in MOTORES:
        if not pr.motor_es_neuronal(identidad, m):
            estado[m] = f"el dispositivo no ofrece el motor {m}"
            continue
        if contrato is None:
            estado[m] = "sin modelo"
            continue
        en = {x.get("nombre"): x.get("sha256") for x in (identidad or {}).get("modelos", [])
              if x.get("motor") == m}
        if contrato.id_dispositivo not in en:
            estado[m] = f"el motor {m} no tiene el modelo {contrato.id}"
        elif en[contrato.id_dispositivo] != contrato.sha256:
            estado[m] = f"el SHA-256 del modelo {contrato.id} en {m} no coincide con el contrato"
        else:
            estado[m] = None
    return estado


def contratos_de_carrera(registro, identidad: dict | None) -> list:
    """Contratos del registro que el dispositivo tiene con **los dos** motores y con el SHA correcto."""
    return [c for c in registro if all(v is None for v in motores_ofrecidos(identidad, c).values())]


def aviso_motores(identidad: dict | None, contrato) -> str | None:
    """Texto para el usuario si falta algún motor; `None` si la carrera es posible."""
    faltan = [f"{NOMBRE[m]}: {r}" for m, r in motores_ofrecidos(identidad, contrato).items() if r]
    return "No se puede hacer la carrera. " + " · ".join(faltan) if faltan else None


# ---------------------------------------------------------------- un fotograma
@dataclass
class CuadroCarrera:
    indice: int
    orden: tuple
    ciclos: dict            # motor -> ciclos del Invoke() (mediana) o None
    ms: dict                # motor -> ms en placa o None
    usb_ms: dict            # motor -> ms de la petición INFERIR medidos en el PC o None
    salida: dict            # motor -> ndarray
    resumen: dict           # motor -> resumen_salida del contrato
    identicas: bool
    sintetico: bool = False
    origen: str = ""

    def texto_resultado(self, motor: str) -> str:
        return texto_resultado(self.resumen[motor])


def texto_resultado(r: dict) -> str:
    """«persona 97,3 %» para clasificaciones; el texto del resumen en los demás casos."""
    if r.get("etiqueta") is not None and r.get("probabilidad") is not None:
        return f"{r['etiqueta']} {100 * r['probabilidad']:.1f} %".replace(".", ",")
    return r.get("texto") or ""


def _mediana(v):
    return float(np.median(v)) if v else None


def _bytes_iguales(a, b) -> bool:
    if a is None or b is None:
        return False
    a, b = np.asarray(a), np.asarray(b)
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


class Carrera:
    """Mide cada fotograma con los dos motores sobre un único `Cliente`."""

    def __init__(self, cliente, contrato, permitir_supuesto: bool = False, modo: str = "observacion"):
        self.cliente, self.contrato, self.permitir_supuesto, self.modo = cliente, contrato, permitir_supuesto, modo
        self.identidad = dict(cliente.identidad or {})
        self.cpu_mhz = self.identidad.get("cpu_mhz")
        self._md = MotorDispositivo(cliente, MOTOR_CPP)
        self._activo: str | None = None
        self.n_cambios_motor = 0

    @property
    def origen(self) -> str:
        return "simulador" if self.identidad.get("simulado") else self.identidad.get("origen", "esp32s3")

    def verificar(self):
        """Lanza ValueError con el motivo si falta un motor o el modelo (no se inventa nada)."""
        a = aviso_motores(self.identidad, self.contrato)
        if a:
            raise ValueError(a)
        if not self.cpu_mhz:
            raise ValueError("La identidad del dispositivo no informa cpu_mhz: no se pueden convertir ciclos a ms")

    def inferir(self, motor: str, x: np.ndarray, modo: str | None = None):
        """Una inferencia con el motor indicado; reconfigura el dispositivo solo si cambia de motor."""
        if self._activo != motor:
            self._md.motor_dispositivo = motor
            self._md.cargar(self.contrato)      # comprueba el SHA-256 y fuerza CONFIGURAR
            self._activo = motor
            self.n_cambios_motor += 1
        return self._md.inferir(x, modo or self.modo, 1)

    def ms(self, ciclos) -> float | None:
        return None if ciclos is None or not self.cpu_mhz else float(ciclos) / (self.cpu_mhz * 1e3)

    def medir(self, x: np.ndarray, indice: int = 0) -> CuadroCarrera:
        orden = MOTORES if indice % 2 == 0 else MOTORES[::-1]
        res = {m: self.inferir(m, x) for m in orden}
        ciclos = {m: _mediana((res[m].extra or {}).get("ciclos_motor")) for m in MOTORES}
        usb = {m: ((res[m].extra or {}).get("usb_host_ms") or {}).get("peticion_inferir") for m in MOTORES}
        salida = {m: res[m].salida for m in MOTORES}
        return CuadroCarrera(
            indice=indice, orden=tuple(orden), ciclos=ciclos, ms={m: self.ms(ciclos[m]) for m in MOTORES},
            usb_ms=usb, salida=salida,
            resumen={m: pr.resumen_salida(salida[m], self.contrato) for m in MOTORES},
            identicas=_bytes_iguales(salida[MOTOR_CPP], salida[MOTOR_RUST]),
            sintetico=any(bool(r.sintetico) for r in res.values()), origen=res[orden[0]].origen)

    def preprocesar(self, imagen: np.ndarray) -> np.ndarray:
        return preprocesar(imagen, self.contrato, self.permitir_supuesto)[0]


# ---------------------------------------------------------------- fuentes de fotogramas
def imagenes_de_fuente(fuente, max_cuadros: int = MAX_CUADROS_DEFECTO, cada: int = 1,
                       repeticiones_imagen: int | None = None):
    """Genera imágenes RGB de la fuente: video (desde el inicio, 1 de cada `cada`), webcam o imagen.

    Una imagen suelta se repite `repeticiones_imagen` veces (por defecto `max_cuadros`) para obtener
    una mediana de tiempos; una carpeta o dataset recorre sus imágenes.
    """
    cada = max(1, int(cada))
    tipo = getattr(fuente, "tipo", None)
    if tipo in ("video", "webcam"):
        if tipo == "video" and hasattr(fuente, "cap"):
            import cv2
            fuente.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            fuente._siguiente = 0
        k = n = 0
        while n < max_cuadros:
            try:
                m = fuente.leer(None)
            except IndexError:
                return
            if k % cada == 0:
                yield m.imagen
                n += 1
            k += 1
        return
    total = len(fuente) or 1
    if total == 1:
        m = fuente.leer(0)
        if m.imagen is None:
            raise ValueError("La fuente es un tensor sin imagen: la carrera necesita una imagen o un video")
        for _ in range(repeticiones_imagen or max_cuadros):
            yield m.imagen
        return
    for i in range(min(total, max_cuadros)):
        m = fuente.leer(i)
        if m.imagen is None:
            raise ValueError("La fuente tiene tensores sin imagen: la carrera necesita imágenes")
        yield m.imagen


def correr_carrera(carrera: Carrera, imagenes, al_cuadro=None, parar: threading.Event | None = None
                   ) -> list[CuadroCarrera]:
    """Mide todos los fotogramas. `al_cuadro(cuadro, imagen)` se llama tras cada uno (debe ser rápido)."""
    carrera.verificar()
    cuadros: list[CuadroCarrera] = []
    for i, im in enumerate(imagenes):
        if parar is not None and parar.is_set():
            break
        c = carrera.medir(carrera.preprocesar(im), i)
        cuadros.append(c)
        if al_cuadro:
            al_cuadro(c, im)
    return cuadros


# ---------------------------------------------------------------- resumen y reproducción
def _tiempo_texto(m: str, ms: float | None) -> str:
    return "no disponible" if ms is None else f"{ms:.3f} ms"


def resumen_carrera(cuadros: list[CuadroCarrera]) -> dict:
    """Medianas, FPS, razón Rust/C++ y concordancia de salidas. Los vacíos valen `None`."""
    n = len(cuadros)
    med, usb, acum = {}, {}, {}
    for m in MOTORES:
        v = [c.ms[m] for c in cuadros if c.ms[m] is not None]
        med[m] = float(np.median(v)) if v else None
        u = [c.usb_ms[m] for c in cuadros if c.usb_ms[m] is not None]
        usb[m] = float(np.median(u)) if u else None
        acum[m] = float(sum(v)) if len(v) == n and n else None
    fps = {m: (1000.0 / med[m] if med[m] else None) for m in MOTORES}
    k = sum(1 for c in cuadros if c.identicas)
    razon = med[MOTOR_CPP] / med[MOTOR_RUST] if med[MOTOR_CPP] and med[MOTOR_RUST] else None
    if razon is None:
        texto = "Comparación no disponible: falta el tiempo de algún motor"
    elif round(razon, 2) == 1.0:
        texto = "Rust y C++ tardan lo mismo (×1,00)"
    elif razon > 1:
        texto = f"Rust ×{razon:.2f} más rápido que C++".replace(".", ",")
    else:
        texto = f"Rust ×{1 / razon:.2f} más lento que C++".replace(".", ",")
    return {"cuadros": n, "mediana_ms": med, "fps": fps, "acumulado_ms": acum, "usb_mediana_ms": usb,
            "razon_cpp_sobre_rust": razon, "texto_razon": texto, "identicas": k,
            "texto_identicas": f"salidas idénticas: {k}/{n}", "sintetico": any(c.sintetico for c in cuadros)}


def finales_de_cuadro(cuadros: list[CuadroCarrera], motor: str) -> list[float]:
    """Instante (ms desde el inicio) en que termina cada fotograma si el motor avanza al ritmo de la placa."""
    t, out = 0.0, []
    for c in cuadros:
        if c.ms[motor] is None:
            raise ValueError(f"Falta el tiempo del fotograma {c.indice} en {motor}")
        t += c.ms[motor]
        out.append(t)
    return out


def cuadro_en(t_ms: float, finales: list[float]) -> int:
    """Índice del fotograma que se está mostrando en `t_ms` (el último si ya terminó)."""
    return min(bisect.bisect_right(finales, t_ms), len(finales) - 1)


# ---------------------------------------------------------------- proceso por capas
def inspeccionar(carrera: Carrera, imagen: np.ndarray) -> dict:
    """Mismo tensor en modo `inspeccion` con los dos motores: entrada del modelo, salidas y ciclos por paso."""
    carrera.verificar()
    x = carrera.preprocesar(imagen)
    res = {m: carrera.inferir(m, x, "inspeccion") for m in MOTORES}
    filas = {m: filas_capas(res[m].por_operador, carrera.cpu_mhz) for m in MOTORES}
    ciclos = {m: _mediana((res[m].extra or {}).get("ciclos_motor")) for m in MOTORES}
    salida = {m: res[m].salida for m in MOTORES}
    return {"tensor": x, "entrada_modelo": tensor_a_imagen(x, carrera.contrato), "resultados": res,
            "filas": filas, "invoke_ms": {m: carrera.ms(ciclos[m]) for m in MOTORES},
            "resumen": {m: pr.resumen_salida(salida[m], carrera.contrato) for m in MOTORES},
            "identicas": _bytes_iguales(salida[MOTOR_CPP], salida[MOTOR_RUST]),
            "alineadas": [f["operador"] for f in filas[MOTOR_CPP]] == [f["operador"] for f in filas[MOTOR_RUST]],
            "sintetico": any(bool(r.sintetico) for r in res.values()), "origen": res[MOTOR_CPP].origen}


def filas_capas(por_operador: list[dict] | None, cpu_mhz) -> list[dict]:
    """Filas `{indice, operador, ciclos, ms}`; `ms` es `None` si falta el reloj de la CPU."""
    return [{"indice": o.get("indice", i), "operador": o.get("operador"), "ciclos": o.get("ciclos"),
             "ms": (o["ciclos"] / (cpu_mhz * 1e3)) if (o.get("ciclos") is not None and cpu_mhz) else None}
            for i, o in enumerate(por_operador or [])]


# ---------------------------------------------------------------- guardado
def dir_carrera(almacen_raiz: Path | str, origen: str) -> Path:
    """Carpeta de una carrera: `<almacén>/<origen>/carrera/<fecha>` (junto a las demás ejecuciones)."""
    return Path(almacen_raiz) / origen / "carrera" / datetime.now().strftime("%Y%m%d-%H%M%S")


def guardar_carrera(destino: Path | str, cuadros: list[CuadroCarrera], carrera: Carrera,
                    meta: dict | None = None) -> Path:
    """Escribe `carrera.csv` (una fila por fotograma) y `manifiesto-carrera.json`. No guarda imágenes."""
    d = Path(destino)
    d.mkdir(parents=True, exist_ok=True)
    ruta = d / "carrera.csv"
    hexa = lambda a: "" if a is None else np.asarray(a).tobytes().hex()  # noqa: E731
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLUMNAS_CSV)
        w.writeheader()
        for c in cuadros:
            w.writerow({
                "indice": c.indice, "orden": ">".join(c.orden),
                "ciclos_cpp": c.ciclos[MOTOR_CPP], "ciclos_rust": c.ciclos[MOTOR_RUST],
                "ms_cpp": c.ms[MOTOR_CPP], "ms_rust": c.ms[MOTOR_RUST],
                "usb_ms_cpp": c.usb_ms[MOTOR_CPP], "usb_ms_rust": c.usb_ms[MOTOR_RUST],
                "salida_cpp_hex": hexa(c.salida[MOTOR_CPP]), "salida_rust_hex": hexa(c.salida[MOTOR_RUST]),
                "identicas": int(c.identicas), "resultado_cpp": c.texto_resultado(MOTOR_CPP),
                "resultado_rust": c.texto_resultado(MOTOR_RUST), "sintetico": int(c.sintetico)})
    ident = carrera.identidad
    (d / "manifiesto-carrera.json").write_text(json.dumps({
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "modelo": {"id": carrera.contrato.id, "sha256": carrera.contrato.sha256},
        "motores": {"cpp": MOTOR_CPP, "rust": MOTOR_RUST}, "modo": carrera.modo,
        "identidad": {k: ident.get(k) for k in ("firmware", "version", "commit", "origen", "cpu_mhz", "simulado")},
        "origen": carrera.origen, "cambios_de_motor": carrera.n_cambios_motor,
        "resumen": resumen_carrera(cuadros), "imagenes_guardadas": False,
        "politica": "mismo tensor a los dos motores por fotograma; el orden se alterna (C++→Rust, Rust→C++); "
                    "ms = ciclos_motor / (cpu_mhz·1000) medidos por el dispositivo con CCOUNT",
        "tiempos": {"ms_cpp/ms_rust": "inferencia en placa", "usb_ms_*": "reloj del PC; incluye USB; no es inferencia"},
        **(meta or {})}, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    return ruta


# ---------------------------------------------------------------- CLI
def lineas_resumen(r: dict, contrato_id: str, origen: str) -> list[str]:
    ms, fps, usb = r["mediana_ms"], r["fps"], r["usb_mediana_ms"]
    L = [f"Modelo {contrato_id} · {r['cuadros']} cuadros · origen {origen}"
         + (" (SIMULADO: valores sintéticos, no son mediciones)" if r["sintetico"] else "")]
    for m in MOTORES:
        L.append(f"  {NOMBRE[m]:<22} {_tiempo_texto(m, ms[m]):>14} por cuadro (mediana, en placa) · "
                 + ("FPS no disponible" if not fps[m] else f"{fps[m]:.1f} FPS"))
    L += [f"  {r['texto_razon']} · {r['texto_identicas']}",
          f"  {NOTA_USB} Mediana: C++ {_tiempo_texto(MOTOR_CPP, usb[MOTOR_CPP])}, "
          f"Rust {_tiempo_texto(MOTOR_RUST, usb[MOTOR_RUST])}"]
    return L


def principal(argv=None, fabrica_cliente=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m neuroyams_lab.carrera",
                                 description="Carrera C++ (tflm-esp-nn) contra Rust (rust-optimizado) sin interfaz")
    ap.add_argument("--puerto", required=True, help="puerto COM de la placa (p. ej. COM12)")
    fu = ap.add_mutually_exclusive_group(required=True)
    fu.add_argument("--video", type=Path)
    fu.add_argument("--imagen", type=Path)
    fu.add_argument("--webcam", type=int, metavar="INDICE")
    ap.add_argument("--modelo", required=True, help="id del contrato (p. ej. colabnas-k2-c3)")
    ap.add_argument("--salida", type=Path, required=True, help="carpeta donde se escribe carrera.csv")
    ap.add_argument("--max-cuadros", type=int, default=MAX_CUADROS_DEFECTO,
                    help="cuadros máximos (en una imagen, repeticiones)")
    ap.add_argument("--cada", type=int, default=1, help="en video, procesa 1 de cada N cuadros")
    ap.add_argument("--permitir-supuesto", action="store_true",
                    help="permite la normalización supuesta x/255 si el modelo no la define")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    from .experimentos import info_git
    from .fuentes import FuenteWebcam, abrir_fuente
    from .modelos import cargar_registro
    contrato = next((c for c in cargar_registro() if c.id == a.modelo), None)
    if contrato is None:
        print(f"Modelo desconocido: {a.modelo}", file=sys.stderr)
        return 2
    if fabrica_cliente is None:
        from .cliente import Cliente
        from .transporte import TransporteSerie

        def fabrica_cliente(puerto, dir_sesion):
            return Cliente(TransporteSerie(puerto), dir_sesion=dir_sesion, reconectar=False)
    a.salida.mkdir(parents=True, exist_ok=True)
    fuente = FuenteWebcam(a.webcam) if a.webcam is not None else abrir_fuente(a.video or a.imagen)
    cliente = fabrica_cliente(a.puerto, a.salida / "sesion")
    try:
        cliente.conectar()
        carrera = Carrera(cliente, contrato, a.permitir_supuesto)
        carrera.verificar()
        cuadros = correr_carrera(carrera, imagenes_de_fuente(fuente, a.max_cuadros, a.cada))
    except (ValueError, OSError, RuntimeError) as e:
        print(f"Error: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    finally:
        cliente.cerrar()
        if hasattr(fuente, "cerrar"):
            fuente.cerrar()
    if not cuadros:
        print("La fuente no produjo ningún cuadro", file=sys.stderr)
        return 1
    meta = {"fuente": {"tipo": fuente.tipo, "cada": a.cada}, "puerto": a.puerto, "commit_host": info_git()}
    guardar_carrera(a.salida, cuadros, carrera, meta)
    r = resumen_carrera(cuadros)
    print("\n".join(lineas_resumen(r, contrato.id, carrera.origen)))
    print(f"CSV: {a.salida / 'carrera.csv'}")
    return 0 if r["identicas"] == r["cuadros"] else 3


if __name__ == "__main__":
    raise SystemExit(principal())
