"""Pruebas del arnés y del informe de la Fase III (PT4) contra un simulador con motores neuronales falsos.

Los fixtures son falsos (generados aquí) y el dispositivo es `DispositivoSimulado` ampliado con
`tflm-esp-nn` y `rust-equivalente`; `rust-optimizado` falta a propósito para comprobar que sale
como «no disponible». Nada de esto es una medición de hardware.
"""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from neuroyams_lab.modelos import cargar_registro
from neuroyams_lab.protocolo import Bandera, Tipo, carga_fin, carga_fragmento, carga_json, crc32
from neuroyams_lab.simulador import FRAGMENTO, DispositivoSimulado
from neuroyams_lab.transporte import TransporteSimulado

RAIZ = Path(__file__).resolve().parents[2]
MODELOS = ("colabnas-k2-c3", "wv-anas-benalla", "wv-benx13")


def _cargar(nombre):
    spec = importlib.util.spec_from_file_location(nombre, RAIZ / "scripts/fase2" / f"{nombre}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


arnes = _cargar("arnes_fase3")
informe = _cargar("informe_fase3")


def salida_falsa(x: np.ndarray) -> bytes:
    """Función determinista que hace de BUILTIN_REF en las pruebas."""
    s = int(x.astype(np.int64).sum())
    return bytes([s % 251, (s * 7 + 3) % 251])


class DispositivoFalso(DispositivoSimulado):
    """Simulador con motores neuronales falsos; `rust-optimizado` no existe."""

    def __init__(self, contratos):
        super().__init__()
        self.contratos = {c.id_dispositivo: c for c in contratos}
        nombres = list(self.contratos)
        self.motores = [{"nombre": "identidad", "tipo": "diagnostico", "modelos": []},
                        {"nombre": "tflm-esp-nn", "tipo": "neuronal", "modelos": nombres},
                        {"nombre": "rust-equivalente", "tipo": "neuronal", "modelos": nombres}]

    def identidad(self):
        d = super().identidad()
        d["modelos"] = [{"motor": m, "nombre": n, "bytes": 1, "sha256": c.sha256}
                        for m in ("tflm-esp-nn", "rust-equivalente") for n, c in self.contratos.items()]
        return d

    def _despachar(self, t):
        if t.tipo == Tipo.CONFIGURAR:
            c = t.json()
            if c["motor"] in ("tflm-esp-nn", "rust-equivalente"):
                self.modo, self.motor, self.modelo = c["modo"], c["motor"], c["modelo"]
                k = self.contratos[c["modelo"]]
                return self._resp(Tipo.ACK, {
                    "secuencia_ref": t.secuencia, "entrada": k.entrada, "salida": k.salida,
                    "memoria": {"arena_total": 1 << 20, "arena_bytes": 100_000 if c["motor"][0] == "t" else 80_000,
                                "scratch_bytes": 0 if c["motor"][0] == "t" else 5_000,
                                "persistente_bytes": 0,
                                "pila_bytes": None if c["motor"][0] == "t" else 4096}})
        return super()._despachar(t)

    def _inferir(self, t):
        if self.motor not in ("tflm-esp-nn", "rust-equivalente"):
            return super()._inferir(t)
        p = t.json()
        d = self.tensores[p["id_tensor"]]
        x = np.frombuffer(bytes(d["datos"]), np.uint8)
        datos = salida_falsa(x)
        rep = int(p.get("repeticiones", 1))
        base = 100_000 if self.motor == "tflm-esp-nn" else 150_000
        ciclos = [base * 3 + i * 1000 for i in range(rep)]  # la primera repetición, la más lenta
        ciclos[0] += 50_000
        id_sal = self.siguiente_id
        self.siguiente_id += 1
        out = self._tx(Tipo.TENSOR_INICIO, carga_json({
            "id_tensor": id_sal, "nombre": "salida", "dtype": "uint8", "forma": [1, 2],
            "escala": 0.0039, "punto_cero": 0, "bytes": 2, "crc32": crc32(datos), "destino": "auto"}))
        out += self._tx(Tipo.TENSOR_FRAGMENTO, carga_fragmento(id_sal, 0, datos))
        out += self._tx(Tipo.TENSOR_FIN, carga_fin(id_sal))
        ops = [{"indice": i, "operador": "CONV_2D", "ciclos": base} for i in range(3)] \
            if self.modo == "inspeccion" else None
        out += self._resp(Tipo.RESULTADO, {
            "secuencia_ref": t.secuencia, "id_tensor_entrada": p["id_tensor"],
            "id_tensor_salida": id_sal, "motor": self.motor, "modelo": self.modelo, "modo": self.modo,
            "origen": "simulador", "sintetico": True, "repeticiones": rep, "ciclos": ciclos,
            "ciclos_motor": ciclos, "tiempo_us": [c // 240 for c in ciclos], "por_operador": ops,
            "memoria": {"arena_total": 1 << 20, "arena_bytes": 100_000 if self.motor == "tflm-esp-nn" else 80_000,
                        "scratch_bytes": 0 if self.motor == "tflm-esp-nn" else 5_000,
                        "persistente_bytes": 0, "sram_libre": 1, "psram_libre": 1,
                        "pila_bytes": None if self.motor == "tflm-esp-nn" else 4096}})
        return out


def _escribir(dir_: Path, nombre: str, entrada: bytes, salida: bytes) -> tuple[str, str]:
    dir_.mkdir(parents=True, exist_ok=True)
    (dir_ / "entrada.bin").write_bytes(entrada)
    (dir_ / "salida.bin").write_bytes(salida)
    return hashlib.sha256(entrada).hexdigest(), hashlib.sha256(salida).hexdigest()


def fabricar_fixtures(raiz: Path, contratos, n_sint=10, n_wv=12):
    rng = np.random.default_rng(1)
    sint, wv = raiz / "sint", raiz / "wv"
    for c in contratos:
        nb = int(np.prod(c.entrada["forma"]))
        filas = []
        for i in range(n_sint):
            x = rng.integers(0, 256, nb, dtype=np.uint8)
            e, s = _escribir(sint / c.id / "sinteticas" / f"{i:02d}", "", x.tobytes(), salida_falsa(x))
            filas.append({"indice": i, "nombre": f"sint{i}", "semilla": i, "sha256_entrada": e,
                          "sha256_salida": s})
        with open(sint / c.id / "sinteticas.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0]))
            w.writeheader()
            w.writerows(filas)
        filas = []
        for n in range(n_wv):
            x = rng.integers(0, 256, nb, dtype=np.uint8)
            ref = salida_falsa(x)
            e, s = _escribir(wv / c.id / f"{n:03d}", "", x.tobytes(), ref)
            filas.append({"n": n, "sha256_entrada": e, "etiqueta": int(np.argmax(list(ref))) if n % 4 else 1 - int(np.argmax(list(ref))),
                          "sha256_salida": s})
        with open(wv / c.id / "indice.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0]))
            w.writeheader()
            w.writerows(filas)
    return sint, wv


@pytest.fixture(scope="module")
def contratos():
    reg = {c.id: c for c in cargar_registro(verificar=False)}
    return [reg[m] for m in MODELOS]


def test_arnes_completo_e_informe(tmp_path, contratos):
    sint, wv = fabricar_fixtures(tmp_path, contratos)
    out = tmp_path / "res"
    tr = TransporteSimulado(DispositivoFalso(contratos))
    rc = arnes.principal(["--salida", str(out), "--fixtures-sinteticas", str(sint),
                          "--fixtures-wv", str(wv), "--arranque", "1", "--simulador"], transporte=tr)
    assert rc == 0
    for n in ("medidas", "equivalencia", "resumen", "memoria", "por_paso"):
        assert (out / f"{n}.csv").is_file(), n
    assert (out / "procedencia.json").is_file()
    resumen = list(csv.DictReader(open(out / "resumen.csv", encoding="utf-8")))
    estado = {(f["motor"], f["modelo"]): f["estado"] for f in resumen}
    for m in MODELOS:
        assert estado[("tflm-esp-nn", m)] == "medido"
        assert estado[("rust-equivalente", m)] == "medido"
        assert estado[("rust-optimizado", m)] == "no_disponible"
    equiv = list(csv.DictReader(open(out / "equivalencia.csv", encoding="utf-8")))
    assert all(f["bytes_distintos_total"] == "0" and f["identicas"] == f["n"] for f in equiv)
    assert all(f["entre_motores_identicas"] == f["n"] for f in equiv)
    medidas = list(csv.DictReader(open(out / "medidas.csv", encoding="utf-8")))
    assert len(medidas) == 2 * 3 * 8 * 11  # 2 motores x 3 modelos x 8 entradas x 11 repeticiones
    assert sum(f["fria"] == "True" for f in medidas) == 2 * 3 * 8
    fila = next(f for f in resumen if f["motor"] == "rust-equivalente" and f["estado"] == "medido")
    assert float(fila["dispersion"]) < 0.02 and fila["dispersion_marcada"] == "False"
    assert fila["top1_n"] == "12" and 0 <= float(fila["top1_ic_inf"]) <= float(fila["top1_ic_sup"]) <= 1
    mem = list(csv.DictReader(open(out / "memoria.csv", encoding="utf-8")))
    assert any(f["pila_bytes"] == "4096" and f["arena_mas_scratch"] == "85000" for f in mem)
    por_paso = list(csv.DictReader(open(out / "por_paso.csv", encoding="utf-8")))
    assert len(por_paso) == 2 * 3 * 3
    prov = json.loads((out / "procedencia.json").read_text(encoding="utf-8"))
    assert prov["simulado"] is True and prov["identidad"]["motores"]

    # Privacidad: ninguna salida contiene la ruta de los fixtures de Wake Vision ni nombres de archivo.
    for f in out.rglob("*"):
        if f.is_file() and f.suffix in (".csv", ".json"):
            if f.name != "procedencia.json":  # allí solo consta el directorio de fixtures, no imágenes
                assert str(wv) not in f.read_text(encoding="utf-8")
    assert "entrada.bin" not in "".join((out / n).read_text(encoding="utf-8")
                                        for n in ("medidas.csv", "equivalencia.csv", "resumen.csv"))

    # Informe
    tam = tmp_path / "tamanos.csv"
    tam.write_text("variante,text_rodata_bytes,data_bss_bytes\nB0,1000,100\nB1,3000,300\nB2,3500,350\n",
                   encoding="utf-8")
    pred = tmp_path / "pred.json"
    pred.write_text(json.dumps({"predicciones": [
        {"modelo": "wv-benx13", "motor": "tflm-esp-nn", "metrica": "ciclos_motor",
         "central": 310000, "min": 300000, "max": 330000}]}), encoding="utf-8")
    assert informe.principal([str(out), "--tamanos", str(tam), "--prediccion", str(pred)]) == 0
    md = (out / "informe.md").read_text(encoding="utf-8")
    assert md.count("SIMULADO") >= 10 and "no_disponible" in md and "no disponible" in md
    assert "IC 95 %" in md and "cociente frente a TFLM" in md and "dentro" in md
    try:
        import matplotlib  # noqa: F401
        assert (out / "latencia-simulado.svg").is_file() and (out / "memoria-simulado.svg").is_file()
    except ImportError:
        assert "matplotlib no está instalado" in md


def test_simulador_real_sin_motores_neuronales(tmp_path, contratos):
    """Contra el simulador sin modificar, todos los motores salen como no disponibles."""
    out = tmp_path / "res"
    assert arnes.principal(["--simulador", "--salida", str(out), "--fixtures-wv", str(tmp_path)]) == 0
    resumen = list(csv.DictReader(open(out / "resumen.csv", encoding="utf-8")))
    assert len(resumen) == 9 and all(f["estado"] == "no_disponible" for f in resumen)
    assert informe.principal([str(out)]) == 0
    assert "SIMULADO" in (out / "informe.md").read_text(encoding="utf-8")


def test_sha_distinto_aborta_el_fixture(tmp_path, contratos):
    sint, wv = fabricar_fixtures(tmp_path, contratos[:1], n_sint=2, n_wv=1)
    p = sint / contratos[0].id / "sinteticas/00/entrada.bin"
    p.write_bytes(p.read_bytes()[:-1] + b"\x7f")
    with pytest.raises(ValueError, match="SHA-256"):
        arnes.cargar_sinteticas(sint, contratos[0].id)
