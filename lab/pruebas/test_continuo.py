"""Bucle continuo con el simulador del dispositivo y un video sintético (sin hardware ni puertos)."""
import csv
import threading
import time

import cv2
import numpy as np
import pytest

from neuroyams_lab import continuo
from neuroyams_lab.cliente import Cliente
from neuroyams_lab.fuentes import FuenteImagen, FuenteVideo, Muestra
from neuroyams_lab.motores import MotorDispositivo, ResultadoMotor
from neuroyams_lab.transporte import TransporteSimulado


def video_sintetico(ruta, n=40, fps=50.0, alto=36, ancho=48):
    """Rectángulos de colores que se desplazan: no contiene personas."""
    w = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"MJPG"), fps, (ancho, alto))
    assert w.isOpened()
    for k in range(n):
        f = np.zeros((alto, ancho, 3), np.uint8)
        x = (k * 2) % (ancho - 10)
        f[8:20, x:x + 10] = (40 + 5 * k % 200, 200, 90)
        w.write(f)
    w.release()
    return ruta


@pytest.fixture
def cliente():
    c = Cliente(TransporteSimulado(), reconectar=False)
    c.conectar()
    yield c
    c.cerrar()


def leer_csv(ruta):
    with open(ruta, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_con_el_simulador_y_un_video_sintetico(tmp_path, cliente):
    v = FuenteVideo(video_sintetico(tmp_path / "v.avi"))
    motor = MotorDispositivo(cliente, "estadisticas")
    motor.cargar(None)
    vistos = []
    b = continuo.BucleContinuo(v, motor, None, "observacion", dict(cliente.identidad),
                               al_cuadro=lambda i, im, r: vistos.append((i["cuadro"], im.shape, r.origen)),
                               dir_salida=tmp_path / "ejec")
    b.iniciar()
    assert b.esperar(30) and not b.ejecutando
    est = b.estadisticas()
    assert est["motivo_fin"] == "fin del video" and est["error"] is None
    assert est["leidos"] == 40 and est["procesados"] >= 1
    assert est["leidos"] == est["procesados"] + est["descartados"]           # nada se pierde sin contar
    assert len(vistos) == est["procesados"] and vistos[0][1] == (36, 48, 3) and vistos[0][2] == "simulador"
    filas = leer_csv(b.ruta_csv)
    assert len(filas) == est["procesados"]
    f = filas[-1]
    assert f["origen"] == "simulador" and f["sintetico"] == "True" and f["modo"] == "observacion"
    assert f["fps_media_movil"] == "" or float(f["fps_media_movil"]) > 0
    assert float(f["host_envio_tensor_ms"]) >= 0 and float(f["host_peticion_inferir_ms"]) >= 0
    assert f["invoke_ciclos"] == "" and f["invoke_ms"] == ""                 # el simulador no mide Invoke()
    assert f["llamada_ciclos_sinteticos"] != ""
    assert f["host_inferencia_ms"] == "" and f["etiqueta_tiempo_host"] == ""   # no se mezclan tiempos
    assert int(f["descartados_acumulados"]) <= est["descartados"]
    # solo CSV y manifiesto: ninguna imagen
    assert sorted(p.name for p in (tmp_path / "ejec").iterdir()) == ["cuadros.csv", "manifiesto-continuo.json"]
    import json
    m = json.loads(b.ruta_manifiesto.read_text(encoding="utf-8"))
    assert m["imagenes_guardadas"] is False and m["totales"]["leidos"] == 40
    v.cerrar()


class MotorLento:
    """Motor falso: tarda `dt` s por cuadro y comprueba que nunca hay dos inferencias a la vez."""
    nombre, origen, capacidades = "lento", "host", {"salida"}

    def __init__(self, dt):
        self.dt, self.activas, self.max_activas, self.llamadas = dt, 0, 0, 0
        self.lock = threading.Lock()

    def inferir(self, x, modo, repeticiones=1):
        with self.lock:
            self.activas += 1
            self.max_activas = max(self.max_activas, self.activas)
        time.sleep(self.dt)
        with self.lock:
            self.activas -= 1
            self.llamadas += 1
        return ResultadoMotor(np.zeros((1, 2), np.int8), tiempos_us=[self.dt * 1e6], origen="host")


def test_una_sola_inferencia_en_vuelo_y_descartes_contados(tmp_path):
    v = FuenteVideo(video_sintetico(tmp_path / "v.avi", n=60, fps=100.0))
    motor = MotorLento(0.05)                       # 20 FPS de proceso frente a 100 FPS del video
    b = continuo.BucleContinuo(v, motor, None, "observacion", None, dir_salida=tmp_path / "e")
    b.iniciar()
    assert b.esperar(30)
    est = b.estadisticas()
    assert motor.max_activas == 1
    assert est["leidos"] == 60 and est["procesados"] == motor.llamadas
    assert est["descartados"] >= 20                # al ritmo de 5:1 se descartan la mayoría
    assert est["leidos"] == est["procesados"] + est["descartados"]
    assert 5 < est["fps_media_movil"] < 25         # ~20 FPS
    f = leer_csv(b.ruta_csv)[-1]
    assert f["origen"] == "host" and f["etiqueta_tiempo_host"] == "host (no extrapolable)"
    assert float(f["host_inferencia_ms"]) == pytest.approx(50.0)
    assert f["invoke_ciclos"] == "" and f["host_envio_tensor_ms"] == ""      # sin campos de dispositivo
    v.cerrar()


class WebcamFalsa:
    tipo, descripcion = "webcam", "webcam falsa"

    def __init__(self):
        self.n = 0

    def __len__(self):
        return None

    def leer(self, i=None):
        time.sleep(0.005)
        self.n += 1
        return Muestra(np.full((24, 32, 3), self.n % 255, np.uint8), None, None, {})


def test_se_detiene_limpiamente_y_no_deja_hilos():
    antes = threading.active_count()
    fin = []
    b = continuo.BucleContinuo(WebcamFalsa(), MotorLento(0.01), None, al_fin=fin.append)
    b.iniciar()
    time.sleep(0.4)
    assert b.ejecutando and b.estadisticas()["procesados"] > 5
    assert b.detener(5.0) is True
    assert not b.ejecutando and fin == ["detenido por el usuario"]
    est = b.estadisticas()
    assert est["leidos"] == est["procesados"] + est["descartados"]
    assert threading.active_count() == antes
    with pytest.raises(RuntimeError):
        b.iniciar()


def test_solo_webcam_y_video(tmp_path):
    img = tmp_path / "a.png"
    cv2.imwrite(str(img), np.zeros((8, 8, 3), np.uint8))
    with pytest.raises(ValueError, match="Webcam y Video"):
        continuo.BucleContinuo(FuenteImagen(img), MotorLento(0), None)


def test_error_del_motor_detiene_el_bucle_e_informa():
    class Roto(MotorLento):
        def inferir(self, *a, **k):
            raise RuntimeError("fallo de prueba")
    b = continuo.BucleContinuo(WebcamFalsa(), Roto(0), None)
    b.iniciar()
    assert b.esperar(10)
    est = b.estadisticas()
    assert est["motivo_fin"] == "error del motor" and "fallo de prueba" in est["error"]
    assert est["leidos"] == est["procesados"] + est["descartados"]


def test_las_lineas_no_mezclan_tiempos_del_host_y_del_dispositivo():
    base = {"cuadro": 3, "fps_instantaneo": 9.0, "fps_media_movil": 8.0, "fps_global": 7.5,
            "latencia_e2e_ms": 120.0, "host_preprocesado_ms": 1.5, "leidos": 10, "procesados": 4,
            "descartados_acumulados": 6, "resultado": "person p=0.900", "sintetico": False}
    host = base | {"origen": "host", "host_inferencia_ms": 33.0}
    txt = "\n".join(continuo.lineas_metricas_continuo(host))
    assert "host (no extrapolable)" in txt and "Invoke() del dispositivo" not in txt
    disp = base | {"origen": "esp32s3", "invoke_ciclos": 2400000.0, "invoke_ms": 10.0,
                   "host_envio_tensor_ms": 30.0, "host_peticion_inferir_ms": 18.0,
                   "espera_usb_ms_derivada": 8.0}
    txt = "\n".join(continuo.lineas_metricas_continuo(disp))
    assert "2400000 ciclos = 10.00 ms" in txt and "reloj del PC" in txt and "no extrapolable" not in txt
    sim = disp | {"origen": "simulador", "sintetico": True, "invoke_ciclos": None, "invoke_ms": None,
                  "espera_usb_ms_derivada": None}
    txt = "\n".join(continuo.lineas_metricas_continuo(sim))
    assert "no disponible" in txt and "simulador: valores sintéticos" in txt
