"""Pruebas de la lógica de presentación (sin Qt) con un doble de prueba del cliente."""
import numpy as np
import pytest

from neuroyams_lab import presentacion as pr
from neuroyams_lab.modelos import cargar_registro
from neuroyams_lab.motores import ModeloNoCoincide, MotorDispositivo, ResultadoMotor


class ClienteFalso:
    """Doble de prueba: identidad y respuestas fijas; solo vive en las pruebas."""

    def __init__(self, contrato, sha=None, memoria=None):
        self.identidad = {
            "cpu_mhz": 240, "componentes": {},
            "motores": [{"nombre": "identidad", "tipo": "diagnostico"},
                        {"nombre": "tflm-esp-nn", "tipo": "neuronal"}],
            "modelos": [{"motor": "tflm-esp-nn", "nombre": contrato.id_dispositivo,
                         "bytes": 1, "sha256": sha or contrato.sha256}],
            "origen": "esp32s3"}
        self.contrato = contrato
        self.memoria = memoria
        self.dir_sesion = None

    def configurar(self, modo, motor, modelo):
        c = self.contrato
        return {"entrada": {k: c.entrada.get(k) for k in ("forma", "dtype", "escala", "punto_cero")},
                "salida": {k: c.salida.get(k) for k in ("forma", "dtype", "escala", "punto_cero")},
                "operadores": 3, "perfil_por_operador": modo == "inspeccion"}

    def enviar_tensor(self, x, escala=None, punto_cero=None):
        return 1

    def inferir(self, id_t, repeticiones):
        n = int(np.prod(self.contrato.salida["forma"]))
        salida = (np.arange(n) % 127 - 60).astype(np.int8).reshape(self.contrato.salida["forma"])
        r = {"ciclos": [2400000] * repeticiones, "ciclos_motor": [2160000, 2400000, 2640000][:repeticiones],
             "memoria": self.memoria, "origen": "esp32s3", "motor": "tflm-esp-nn",
             "modelo": self.contrato.id_dispositivo,
             "por_operador": [{"indice": 0, "operador": "CONV_2D", "ciclos": 300},
                              {"indice": 1, "operador": "SOFTMAX", "ciclos": 100}]}
        return r, {}, salida

    def vaciar_registros(self):
        pass


@pytest.fixture(scope="module")
def registro():
    return cargar_registro()


@pytest.fixture(scope="module")
def contrato(registro):
    return next(c for c in registro if c.id == "mcunet-in0")


def test_filtrado_de_contratos_por_identidad(registro, contrato):
    cli = ClienteFalso(contrato)
    assert pr.motor_es_neuronal(cli.identidad, "tflm-esp-nn")
    assert not pr.motor_es_neuronal(cli.identidad, "identidad")
    ops = pr.opciones_modelos(registro, cli.identidad, "tflm-esp-nn")
    assert [o.contrato.id for o in ops] == ["mcunet-in0"]
    assert ops[0].coincide and "coincide" in ops[0].texto_sha and "NO" not in ops[0].texto_sha
    assert pr.opciones_modelos(registro, cli.identidad, "identidad") == []


def test_sha_distinto_se_marca(registro, contrato):
    cli = ClienteFalso(contrato, sha="0" * 64)
    (o,) = pr.opciones_modelos(registro, cli.identidad, "tflm-esp-nn")
    assert not o.coincide and "NO coincide" in o.texto_sha
    motor = MotorDispositivo(cli, "tflm-esp-nn")
    with pytest.raises(ModeloNoCoincide):
        motor.cargar(contrato)


def test_metricas_ciclos_a_microsegundos_y_none(registro, contrato):
    cli = ClienteFalso(contrato, memoria={"sram_libre": 1000, "psram_libre": None, "arena_total": 4096,
                                          "arena_bytes": 2048, "scratch_bytes": None,
                                          "persistente_bytes": 512})
    motor = MotorDispositivo(cli, "tflm-esp-nn")
    motor.cargar(contrato)
    res = motor.inferir(np.zeros(contrato.entrada["forma"], np.int8), "benchmark", 3)
    m = pr.metricas_dispositivo(res, cli.identidad, "benchmark")
    assert m["invoke_ciclos"] == {"mediana": 2400000.0, "min": 2160000.0, "max": 2640000.0, "n": 3}
    assert m["invoke_us"]["mediana"] == pytest.approx(10000.0)     # 2 400 000 / 240 MHz
    assert m["invoke_us"]["min"] == pytest.approx(9000.0)
    assert m["fuente"] == pr.FUENTE_MEDIDA and m["operadores"] == 3
    txt = "\n".join(pr.lineas_metricas(m))
    assert "2048 / 4096 B" in txt and "PSRAM libre: no disponible" in txt
    assert "Scratch: no disponible" in txt and "(CCOUNT)" in txt
    assert "Pila máxima del motor: no disponible" in txt  # sin pila_bytes no se inventa


def test_metricas_muestran_la_pila_si_el_motor_la_mide(registro, contrato):
    cli = ClienteFalso(contrato, memoria={"sram_libre": 1000, "psram_libre": None, "arena_total": 4096,
                                          "arena_bytes": 2048, "scratch_bytes": 0,
                                          "persistente_bytes": 0, "pila_bytes": 3210})
    motor = MotorDispositivo(cli, "tflm-esp-nn")
    motor.cargar(contrato)
    res = motor.inferir(np.zeros(contrato.entrada["forma"], np.int8), "benchmark", 3)
    m = pr.metricas_dispositivo(res, cli.identidad, "benchmark")
    assert m["memoria"]["pila_bytes"] == 3210
    assert "Pila máxima del motor: 3210 B" in "\n".join(pr.lineas_metricas(m))


def test_metricas_sin_datos_no_inventa(contrato):
    res = ResultadoMotor(salida=None, origen="esp32s3")
    m = pr.metricas_dispositivo(res, {"cpu_mhz": None}, "observacion")
    assert m["invoke_ciclos"] is None and m["invoke_us"] is None and m["operadores"] is None
    txt = "\n".join(pr.lineas_metricas(m))
    assert txt.count("no disponible") >= 6


def test_metricas_simulador_marcadas_como_sinteticas():
    res = ResultadoMotor(salida=None, origen="simulador", sintetico=True, ciclos=[10])
    assert pr.metricas_dispositivo(res, {"cpu_mhz": 240}, "observacion")["fuente"] == pr.FUENTE_SINTETICA


def test_filas_por_operador():
    f = pr.filas_por_operador([{"indice": 0, "operador": "A", "ciclos": 300},
                               {"indice": 1, "operador": "B", "ciclos": 100}])
    assert [x["porcentaje"] for x in f] == [75.0, 25.0]
    assert pr.filas_por_operador(None) == []
    assert pr.filas_por_operador([{"indice": 0, "operador": "A", "ciclos": 0}])[0]["porcentaje"] is None


def test_clasificacion_y_aviso_hipotesis(registro, contrato):
    salida = np.arange(1000, dtype=np.int64).astype(np.int8).reshape(1, 1000)
    top = pr.filas_clasificacion(salida, contrato)
    assert len(top) == 5 and {"etiqueta", "probabilidad", "probabilidad_origen", "q"} <= set(top[0])
    assert top[0]["probabilidad_origen"] in ("softmax en el host", "modelo (softmax)")
    assert pr.filas_clasificacion(np.zeros((1, 3), np.int8), contrato) == []     # no encaja
    assert pr.filas_clasificacion(None, contrato) == []
    hip = next(c for c in registro if c.entrada.get("estado_preprocesado") == "hipotesis")
    assert pr.aviso_preprocesado(hip) == pr.AVISO_HIPOTESIS
    assert pr.aviso_preprocesado(contrato) is None


def test_comparar_con_host_y_registro_serializable(contrato):
    import json
    cli = ClienteFalso(contrato)
    motor = MotorDispositivo(cli, "tflm-esp-nn")
    motor.cargar(contrato)
    x = np.zeros(contrato.entrada["forma"], np.int8)
    res = motor.inferir(x, "inspeccion", 1)

    class HostFalso:
        def __init__(self, salida):
            self.salida = salida

        def inferir(self, x, modo):
            return ResultadoMotor(salida=self.salida, origen="host", tiempos_us=[1.0])

    a = pr.analisis_resultado(res, x, contrato, cli.identidad, "inspeccion", HostFalso(res.salida.copy()))
    c = a["comparacion_host"]
    assert c["identica"] and c["elementos_distintos"] == 0 and c["top1_igual"]
    assert "tiempo" in "\n".join(pr.lineas_comparacion(c)).lower()
    assert [o["porcentaje"] for o in a["por_operador"]] == [75.0, 25.0]
    otra = res.salida.copy()
    otra[0, 0] += 5
    c2 = pr.analisis_resultado(res, x, contrato, cli.identidad, "inspeccion", HostFalso(otra))["comparacion_host"]
    assert not c2["identica"] and c2["max_abs_dif_q"] == 5
    json.dumps(a)                                    # va al manifiesto: debe ser serializable

    class HostRoto:
        def inferir(self, x, modo):
            raise RuntimeError("sin TFLite")
    err = pr.analisis_resultado(res, x, contrato, cli.identidad, "inspeccion", HostRoto())["comparacion_host"]
    assert "sin TFLite" in err["error"] and "sin TFLite" in pr.lineas_comparacion(err)[0]
    assert pr.analisis_resultado(res, x, contrato, None, "inspeccion", HostFalso(res.salida))["comparacion_host"] is None
