"""Registro de modelos (sección 8): contratos JSON en `lab/modelos/`.

La aplicación no decide qué arquitecturas se seleccionan: solo carga las que figuran en
el registro. Los pesos no se copian; el contrato apunta a una ruta local y a su SHA-256.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .fuentes import sha256_archivo
from .rutas import dir_modelos, raiz_neuroyams

NOTA_PENDIENTE = "pendiente de validación por 1chan; la aplicación no selecciona arquitecturas"


@dataclass
class ContratoModelo:
    id: str
    nombre: str
    familia: str
    paper: str | None
    ruta: str
    sha256: str
    entrada: dict
    salida: dict
    validacion: dict
    nota: str | None = None
    archivo_json: str | None = None
    hash_coincide: bool | None = None   # None: el archivo del modelo no está en este equipo
    extra: dict = field(default_factory=dict)
    # Copia para la referencia de host cuando el original no carga en TFLite (p. ej.
    # person_detect reparado); el firmware usa siempre `ruta`.
    ruta_host: str | None = None
    sha256_host: str | None = None
    hash_host_coincide: bool | None = None
    # Nombre del modelo en el firmware (`IDENTIDAD.modelos`); por defecto, `id`.
    nombre_dispositivo: str | None = None
    datos: dict = field(default_factory=dict)  # el JSON completo, sin interpretar

    @property
    def ruta_absoluta(self) -> Path:
        p = Path(self.ruta)
        return p if p.is_absolute() else raiz_neuroyams() / p

    @property
    def presente(self) -> bool:
        return self.ruta_absoluta.is_file()

    @property
    def ruta_referencia_host(self) -> Path:
        """Archivo que ejecuta el motor de host: `ruta_host` si existe, si no `ruta`."""
        if self.ruta_host:
            p = Path(self.ruta_host)
            return p if p.is_absolute() else raiz_neuroyams() / p
        return self.ruta_absoluta

    @property
    def id_dispositivo(self) -> str:
        return self.nombre_dispositivo or self.id

    def verificar_hash(self) -> bool | None:
        self.hash_coincide = (sha256_archivo(self.ruta_absoluta) == self.sha256
                              if self.presente else None)
        if self.ruta_host:
            r = self.ruta_referencia_host
            self.hash_host_coincide = (sha256_archivo(r) == self.sha256_host) if r.is_file() else None
        return self.hash_coincide

    def a_dict(self) -> dict:
        return {"id": self.id, "nombre": self.nombre, "familia": self.familia, "paper": self.paper,
                "ruta": self.ruta, "sha256": self.sha256, "entrada": self.entrada,
                "salida": self.salida, "validacion": self.validacion, "nota": self.nota}


def leer_etiquetas(ruta: Path) -> list[str]:
    """Etiquetas por índice: `.tsv` (índice, wnid, nombre) o `.txt` (una por línea)."""
    lineas = [l for l in Path(ruta).read_text(encoding="utf-8").splitlines() if l.strip()]
    if Path(ruta).suffix == ".tsv":
        filas = [l.split("	") for l in lineas]
        if [int(f[0]) for f in filas] != list(range(len(filas))):
            raise ValueError(f"{ruta}: los índices no son 0..N-1 en orden")
        return [f"{f[2]} [{f[1]}]" for f in filas]
    return lineas


def cargar_contrato(archivo: Path, verificar: bool = True) -> ContratoModelo:
    d = json.loads(Path(archivo).read_text(encoding="utf-8"))
    salida = dict(d["salida"])
    if salida.get("etiquetas_archivo") and not salida.get("etiquetas"):
        # Ruta relativa a la raíz del repositorio (lab/ está en su raíz).
        ruta = Path(__file__).resolve().parents[2] / salida["etiquetas_archivo"]
        salida["etiquetas"] = leer_etiquetas(ruta)
        # `binaria_umbral`: una salida y dos etiquetas (sin persona / persona).
        n = 2 if salida.get("tipo") == "binaria_umbral" else salida["forma"][-1]
        if len(salida["etiquetas"]) != n:
            raise ValueError(f"{archivo}: {len(salida['etiquetas'])} etiquetas para {n} clases")
    c = ContratoModelo(id=d["id"], nombre=d["nombre"], familia=d.get("familia", ""),
                       paper=d.get("paper"), ruta=d["ruta"], sha256=d["sha256"],
                       entrada=d["entrada"], salida=salida, validacion=d["validacion"],
                       nota=d.get("nota"), archivo_json=str(archivo),
                       extra=d.get("limitaciones", {}), ruta_host=d.get("ruta_host"),
                       sha256_host=d.get("sha256_host"),
                       nombre_dispositivo=d.get("nombre_dispositivo"), datos=d)
    if verificar:
        c.verificar_hash()
    return c


def cargar_registro(directorio: Path | None = None, verificar: bool = True) -> list[ContratoModelo]:
    d = Path(directorio) if directorio else dir_modelos()
    if not d.is_dir():
        return []
    return [cargar_contrato(p, verificar) for p in sorted(d.glob("*.json"))]


def _un_valor(lista, defecto=None):
    return lista[0] if lista else defecto


def crear_contrato_desde_tflite(id: str, nombre: str, familia: str, paper: str | None,
                                ruta_relativa: str, normalizacion: str | None,
                                origen_normalizacion: str, proceso=None,
                                etiquetas: list[str] | None = None) -> ContratoModelo:
    """Genera un contrato leyendo forma, dtype, escala y punto cero del propio modelo.

    `normalizacion` y su justificación las decide quien invoca; no se infieren aquí.
    """
    from .tflite_host import ProcesoTFLite
    propio = proceso is None
    proceso = proceso or ProcesoTFLite()
    try:
        ruta = raiz_neuroyams() / ruta_relativa
        g = proceso.cargar(ruta)
    finally:
        if propio:
            proceso.cerrar()
    tens = {t["indice"]: t for t in g["tensores"]}
    ti, ts = tens[g["entradas"][0]], tens[g["salidas"][0]]
    canales = ti["forma"][-1]
    entrada = {"forma": ti["forma"], "dtype": ti["dtype"],
               "escala": _un_valor(ti["escalas"]), "punto_cero": _un_valor(ti["puntos_cero"]),
               "color": "GRIS" if canales == 1 else "RGB",
               "normalizacion": normalizacion, "normalizacion_origen": origen_normalizacion,
               "redimension": "bilineal",
               "convencion": "q = clip(round(x_real/escala) + punto_cero, qmin, qmax); "
                             "round = redondeo al par más cercano (numpy.rint)"}
    salida = {"tipo": "clasificacion" if len(ts["forma"]) == 2 else "tensor", "forma": ts["forma"],
              "dtype": ts["dtype"], "escala": _un_valor(ts["escalas"]),
              "punto_cero": _un_valor(ts["puntos_cero"]), "etiquetas": etiquetas}
    c = ContratoModelo(
        id=id, nombre=nombre, familia=familia, paper=paper, ruta=ruta_relativa,
        sha256=sha256_archivo(ruta), entrada=entrada, salida=salida,
        validacion={"estado": "pendiente", "por": None, "referencia": None, "motor": None,
                    "tolerancia": None},
        nota=NOTA_PENDIENTE)
    if not g.get("ejecutable", True):
        c.extra["no_ejecutable_en_host"] = g.get("motivo_ejecucion")
    c.hash_coincide = True
    return c


def guardar_contrato(c: ContratoModelo, directorio: Path | None = None) -> Path:
    d = Path(directorio) if directorio else dir_modelos()
    d.mkdir(parents=True, exist_ok=True)
    d_json = c.a_dict()
    if c.extra:
        d_json["limitaciones"] = c.extra
    p = d / f"{c.id}.json"
    p.write_text(json.dumps(d_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return p
