"""Modo continuo para webcam y video: un hilo lector, un hilo de inferencia y una sola inferencia en vuelo.

Diseño:

- **Lector** (hilo propio): lee la fuente y deja el cuadro más reciente en un único hueco.
  Si el hueco aún contiene un cuadro que nadie procesó, ese cuadro se **descarta** y se
  cuenta. En video, el lector respeta el ritmo del archivo (`fps`); en webcam, el ritmo lo
  impone la cámara.
- **Procesador** (hilo propio): toma el cuadro del hueco, lo preprocesa, llama a
  `motor.inferir` y publica el resultado. Solo hay una llamada al motor a la vez, así que el
  cliente USB sigue su control de flujo habitual (tensor con ACK por fragmento y una petición
  `INFERIR` pendiente); no se envía nada en ráfaga ni se toca la configuración del puerto
  (ver `docs/lab/causa-fallo-usb.md`).
- Los tiempos del host y los del dispositivo van en campos separados y nunca se suman ni se
  restan: `host_*` son relojes del PC; `invoke_*` los mide el dispositivo con CCOUNT.
- El CSV por cuadro solo guarda métricas y resultados. **No se guarda ninguna imagen**
  (la webcam puede mostrar personas).
"""
from __future__ import annotations

import csv
import json
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np

from . import presentacion as pr
from .preprocesado import preprocesar

ETIQUETA_HOST = "host (no extrapolable)"
COLUMNAS_CSV = [
    "cuadro", "t_captura_s", "t_resultado_s", "latencia_e2e_ms", "fps_instantaneo", "fps_media_movil",
    "descartados_acumulados", "origen", "sintetico", "motor", "modelo", "modo",
    "host_preprocesado_ms", "host_envio_tensor_ms", "host_peticion_inferir_ms",
    "espera_usb_ms_derivada", "invoke_ciclos", "invoke_ms", "llamada_ciclos_sinteticos",
    "host_inferencia_ms", "etiqueta_tiempo_host", "tipo_salida", "resultado", "etiqueta",
    "probabilidad", "porcentaje_primer_plano"]


def _mediana(v):
    return float(np.median(v)) if v else None


class BucleContinuo:
    """Bucle de inferencia continua sobre una fuente `webcam` o `video`.

    `al_cuadro(info, imagen, res)` se invoca en el hilo de inferencia con el dict de métricas
    del cuadro, la imagen RGB original y el `ResultadoMotor`; `al_fin(motivo)` se invoca una
    vez al terminar. Ambos deben ser rápidos (la interfaz los convierte en señales de Qt).
    """

    def __init__(self, fuente, motor, contrato, modo: str = "observacion", identidad: dict | None = None,
                 permitir_supuesto: bool = False, al_cuadro=None, al_fin=None,
                 dir_salida: Path | str | None = None, ventana_fps: int = 20,
                 repetir_video: bool = False, reloj=time.perf_counter):
        if getattr(fuente, "tipo", None) not in ("webcam", "video"):
            raise ValueError("El modo continuo solo admite las fuentes Webcam y Video")
        self.fuente, self.motor, self.contrato, self.modo = fuente, motor, contrato, modo
        self.identidad = identidad
        self.permitir_supuesto = permitir_supuesto
        self.al_cuadro, self.al_fin = al_cuadro, al_fin
        self.dir_salida = Path(dir_salida) if dir_salida else None
        self.ventana_fps, self.repetir_video, self._reloj = ventana_fps, repetir_video, reloj
        self._cv = threading.Condition()
        self._parar = threading.Event()
        self._hueco: tuple | None = None          # (n, imagen, t_captura)
        self._lector_fin = False
        self._hilos: list[threading.Thread] = []
        self._terminado = threading.Event()
        self._csv = self._f_csv = None
        # contadores (protegidos por `_cv`)
        self.leidos = self.procesados = self.descartados = 0
        self.motivo_fin: str | None = None
        self.error: str | None = None
        self.error_callback: str | None = None
        self._t0 = 0.0
        self._t_res: deque = deque(maxlen=max(2, ventana_fps))
        self.fps_media_movil: float | None = None
        self.fps_global: float | None = None
        self.ultimo: dict | None = None
        self.ruta_csv: Path | None = None
        self.ruta_manifiesto: Path | None = None

    # ---------------------------------------------------------------- control
    @property
    def ejecutando(self) -> bool:
        return any(h.is_alive() for h in self._hilos)

    def iniciar(self):
        if self._hilos:
            raise RuntimeError("El bucle ya se inició; cree otro")
        if self.dir_salida is not None:
            self._abrir_csv()
        self._t0 = self._reloj()
        self._hilos = [threading.Thread(target=self._lector, name="continuo-lector", daemon=True),
                       threading.Thread(target=self._procesador, name="continuo-inferencia", daemon=True)]
        for h in self._hilos:
            h.start()

    def detener(self, timeout: float = 15.0) -> bool:
        """Pide parar y espera a los hilos. Devuelve True si terminaron dentro del plazo."""
        self._parar.set()
        with self._cv:
            self._cv.notify_all()
        fin = time.monotonic() + timeout
        for h in self._hilos:
            h.join(max(0.0, fin - time.monotonic()))
        return not self.ejecutando

    def esperar(self, timeout: float | None = None) -> bool:
        """Bloquea hasta que el bucle termina solo (fin de video, error) o vence `timeout`."""
        return self._terminado.wait(timeout)

    def estadisticas(self) -> dict:
        with self._cv:
            return {"leidos": self.leidos, "procesados": self.procesados, "descartados": self.descartados,
                    "fps_media_movil": self.fps_media_movil, "fps_global": self.fps_global,
                    "motivo_fin": self.motivo_fin, "error": self.error}

    # ---------------------------------------------------------------- hilos
    def _lector(self):
        fuente = self.fuente
        fps = getattr(fuente, "fps", None) if fuente.tipo == "video" else None
        n = 0
        t_ini = self._reloj()
        try:
            while not self._parar.is_set():
                if fps:   # video: ritmo del archivo, sin adelantarse al reloj
                    espera = t_ini + n / fps - self._reloj()
                    if espera > 0 and self._parar.wait(espera):
                        break
                try:
                    m = fuente.leer(None)
                except IndexError:
                    if self.repetir_video and hasattr(fuente, "cap"):
                        import cv2
                        fuente.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        fuente._siguiente = 0
                        t_ini, n = self._reloj(), 0
                        continue
                    self.motivo_fin = "fin del video"
                    break
                t_cap = self._reloj() - self._t0
                with self._cv:
                    self.leidos += 1
                    if self._parar.is_set():       # leído justo al detener: no se procesará
                        self.descartados += 1
                        break
                    if self._hueco is not None:
                        self.descartados += 1      # el cuadro anterior nadie lo procesó
                    self._hueco = (n, m.imagen, t_cap)
                    self._cv.notify_all()
                n += 1
        except Exception as e:  # noqa: BLE001 - se informa por `error`; no se pierde el bucle en silencio
            self.error = f"lectura: {type(e).__name__}: {e}"
            self.motivo_fin = "error de lectura"
        finally:
            with self._cv:
                self._lector_fin = True
                self._cv.notify_all()

    def _siguiente(self):
        with self._cv:
            while self._hueco is None and not self._parar.is_set() and not self._lector_fin:
                self._cv.wait(0.2)
            if self._hueco is None:
                return None
            h, self._hueco = self._hueco, None
            return h

    def _procesador(self):
        en_curso = False
        try:
            while not self._parar.is_set():
                h = self._siguiente()
                if h is None:
                    break
                en_curso = True
                self._procesar(*h)
                en_curso = False
        except Exception as e:  # noqa: BLE001
            if en_curso:                       # el cuadro que falló tampoco se procesó
                with self._cv:
                    self.descartados += 1
            self.error = f"{type(e).__name__}: {e}"
            self.motivo_fin = "error del motor"
        finally:
            self._parar.set()      # el lector también debe terminar
            with self._cv:
                if self._hueco is not None:     # cuadro leído y nunca procesado
                    self.descartados += 1
                    self._hueco = None
                self._cv.notify_all()
            if self.motivo_fin is None:
                self.motivo_fin = "detenido por el usuario"
            self._cerrar_csv()
            self._terminado.set()
            if self.al_fin:
                try:
                    self.al_fin(self.motivo_fin)
                except Exception:  # noqa: BLE001
                    pass

    # ---------------------------------------------------------------- un cuadro
    def _procesar(self, n: int, imagen: np.ndarray, t_cap: float):
        t_a = time.perf_counter()
        x, _ = preprocesar(imagen, self.contrato, self.permitir_supuesto)
        t_pre = (time.perf_counter() - t_a) * 1e3
        res = self.motor.inferir(x, self.modo, 1)
        t_fin = self._reloj() - self._t0
        info = self._metricas(n, res, t_cap, t_fin, t_pre)
        with self._cv:
            self.procesados += 1
            self._t_res.append(t_fin)
            if len(self._t_res) >= 2 and self._t_res[-1] > self._t_res[0]:
                self.fps_media_movil = (len(self._t_res) - 1) / (self._t_res[-1] - self._t_res[0])
            if t_fin > 0:
                self.fps_global = self.procesados / t_fin
            info["fps_media_movil"] = self.fps_media_movil
            info["descartados_acumulados"] = self.descartados
            info["leidos"] = self.leidos
            info["procesados"] = self.procesados
            info["fps_global"] = self.fps_global
        self.ultimo = info
        self._escribir_csv(info)
        if self.al_cuadro:
            try:
                self.al_cuadro(info, imagen, res)
            except Exception as e:  # noqa: BLE001 - un fallo al mostrar no debe parar la inferencia
                self.error_callback = f"{type(e).__name__}: {e}"

    def _metricas(self, n, res, t_cap, t_fin, t_pre) -> dict:
        previo = self._t_res[-1] if self._t_res else None
        extra = res.extra or {}
        cpu = (self.identidad or {}).get("cpu_mhz")
        es_disp = self.identidad is not None
        ciclos = extra.get("ciclos_motor") if es_disp else None
        invoke_ciclos = _mediana(ciclos)
        invoke_ms = invoke_ciclos / (cpu * 1e3) if (invoke_ciclos is not None and cpu) else None
        usb = extra.get("usb_host_ms") or {}
        envio, peticion = usb.get("envio_tensor"), usb.get("peticion_inferir")
        # Resta derivada, informada aparte: ida y vuelta de INFERIR menos el Invoke() medido.
        espera = peticion - invoke_ms if (peticion is not None and invoke_ms is not None) else None
        t_host = _mediana(res.tiempos_us) / 1e3 if (not es_disp and res.tiempos_us) else None
        resumen = pr.resumen_salida(res.salida, self.contrato)
        return {
            "cuadro": n, "t_captura_s": t_cap, "t_resultado_s": t_fin,
            "latencia_e2e_ms": (t_fin - t_cap) * 1e3,
            "fps_instantaneo": 1.0 / (t_fin - previo) if previo is not None and t_fin > previo else None,
            "origen": res.origen, "sintetico": bool(res.sintetico),
            "motor": extra.get("motor_dispositivo") or getattr(self.motor, "nombre", ""),
            "modelo": self.contrato.id if self.contrato else None, "modo": self.modo,
            "host_preprocesado_ms": t_pre, "host_envio_tensor_ms": envio,
            "host_peticion_inferir_ms": peticion, "espera_usb_ms_derivada": espera,
            "invoke_ciclos": invoke_ciclos, "invoke_ms": invoke_ms,
            "llamada_ciclos_sinteticos": _mediana(res.ciclos) if res.sintetico else None,
            "host_inferencia_ms": t_host,
            "etiqueta_tiempo_host": ETIQUETA_HOST if t_host is not None else None,
            "tipo_salida": resumen.get("tipo"), "resultado": resumen.get("texto"),
            "etiqueta": resumen.get("etiqueta"), "probabilidad": resumen.get("probabilidad"),
            "porcentaje_primer_plano": resumen.get("porcentaje_primer_plano"),
            "resumen": resumen}

    # ---------------------------------------------------------------- CSV y manifiesto
    def _abrir_csv(self):
        d = self.dir_salida
        d.mkdir(parents=True, exist_ok=True)
        self.ruta_csv = d / "cuadros.csv"
        self._f_csv = open(self.ruta_csv, "w", newline="", encoding="utf-8")
        self._csv = csv.DictWriter(self._f_csv, COLUMNAS_CSV, extrasaction="ignore")
        self._csv.writeheader()
        self.ruta_manifiesto = d / "manifiesto-continuo.json"
        self.ruta_manifiesto.write_text(json.dumps({
            "inicio": datetime.now().isoformat(timespec="seconds"),
            "fuente": {"tipo": self.fuente.tipo,   # sin nombre de archivo ni descripción: pueden ser privados
                       "fotogramas": getattr(self.fuente, "n", None)},
            "modelo": None if self.contrato is None else {"id": self.contrato.id, "sha256": self.contrato.sha256},
            "motor": getattr(self.motor, "nombre", str(self.motor)), "modo": self.modo,
            "identidad": self.identidad and {k: self.identidad.get(k) for k in
                                             ("firmware", "version", "commit", "origen", "cpu_mhz", "simulado")},
            "politica": "una inferencia en vuelo; los cuadros que llegan mientras se procesa se descartan y se cuentan",
            "imagenes_guardadas": False,
            "tiempos": "host_* son relojes del PC (no extrapolables al ESP32-S3); invoke_* los mide el "
                       "dispositivo con CCOUNT; espera_usb_ms_derivada = host_peticion_inferir_ms - invoke_ms"},
            indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def _escribir_csv(self, info: dict):
        if self._csv is not None:
            self._csv.writerow({k: ("" if v is None else v) for k, v in info.items()})
            self._f_csv.flush()

    def _cerrar_csv(self):
        if self._f_csv is not None:
            self._f_csv.close()
            self._f_csv = self._csv = None
            if self.ruta_manifiesto is not None:     # cierra el manifiesto con los totales
                m = json.loads(self.ruta_manifiesto.read_text(encoding="utf-8"))
                m["fin"] = datetime.now().isoformat(timespec="seconds")
                m["motivo_fin"] = self.motivo_fin
                m["totales"] = {"leidos": self.leidos, "procesados": self.procesados,
                                "descartados": self.descartados, "fps_global": self.fps_global}
                self.ruta_manifiesto.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n",
                                                encoding="utf-8")


def dir_continuo(almacen_raiz: Path, origen: str) -> Path:
    """Carpeta de ejecución del modo continuo: `<almacén>/<origen>/continuo/<fecha>`."""
    return Path(almacen_raiz) / origen / "continuo" / datetime.now().strftime("%Y%m%d-%H%M%S")


def superponer_resultado(imagen: np.ndarray, info: dict, contrato, res) -> np.ndarray:
    """Cuadro con el resultado encima: texto y, en segmentación, la máscara. Solo para mostrar."""
    import cv2
    img = np.ascontiguousarray(imagen)
    if contrato is not None and contrato.salida.get("tipo") == "segmentacion":
        m = pr.mascara_segmentacion(res.salida, contrato)
        if m is not None:
            alto, ancho = img.shape[:2]
            capa = cv2.resize(m.astype(np.uint8), (ancho, alto), interpolation=cv2.INTER_NEAREST).astype(bool)
            out = img.astype(np.float32)
            out[capa] = 0.5 * out[capa] + 0.5 * np.array((255, 0, 0), np.float32)
            img = np.clip(np.rint(out), 0, 255).astype(np.uint8)
    txt = info.get("resultado") or ""
    etiqueta = {"host": ETIQUETA_HOST, "simulador": "SIMULADO"}.get(info.get("origen"), "ESP32-S3")
    for i, linea in enumerate((txt, etiqueta)):
        y = 18 + 18 * i
        cv2.putText(img, linea, (6, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(img, linea, (6, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def _ms(v, dec=2):
    return pr.NO_DISPONIBLE if v is None else f"{v:.{dec}f} ms"


def lineas_metricas_continuo(info: dict | None, est: dict | None = None) -> list[str]:
    """Texto de las métricas en vivo. Los tiempos del host y del dispositivo van en bloques distintos."""
    if info is None:
        return ["Sin cuadros procesados."]
    fmt = lambda v: pr.NO_DISPONIBLE if v is None else f"{v:.1f}"  # noqa: E731
    L = [f"Cuadro {info['cuadro']} · FPS de extremo a extremo: instantáneo {fmt(info.get('fps_instantaneo'))}"
         f" · media móvil {fmt(info.get('fps_media_movil'))} · global {fmt(info.get('fps_global'))}",
         f"Latencia captura → resultado: {_ms(info['latencia_e2e_ms'], 1)} "
         f"(reloj del PC; preprocesado {_ms(info['host_preprocesado_ms'], 2)})",
         f"Cuadros: leídos {info.get('leidos')} · procesados {info.get('procesados')} · "
         f"descartados {info.get('descartados_acumulados')}"]
    if info["origen"] == "host":
        L += [f"Inferencia en el host: {_ms(info['host_inferencia_ms'])} — {ETIQUETA_HOST}",
              "Sin Invoke() de dispositivo: el motor es el host."]
    else:
        sint = " (simulador: valores sintéticos, no son una medición)" if info["sintetico"] else ""
        ciclos = info["invoke_ciclos"]
        L += [f"Invoke() del dispositivo: "
              + (pr.NO_DISPONIBLE if ciclos is None else f"{ciclos:.0f} ciclos = {_ms(info['invoke_ms'])}") + sint,
              f"USB (reloj del PC): envío del tensor {_ms(info['host_envio_tensor_ms'])} · petición INFERIR "
              f"{_ms(info['host_peticion_inferir_ms'])} (incluye el Invoke() y la devolución)",
              f"Espera USB derivada (petición − Invoke()): {_ms(info['espera_usb_ms_derivada'])}"]
    L.append(f"Resultado: {info['resultado']}")
    return L
