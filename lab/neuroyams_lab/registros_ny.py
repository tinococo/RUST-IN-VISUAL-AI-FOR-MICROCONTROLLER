"""Lector de registros de texto `NY,1` emitidos por el firmware TFLM.

Formato: `NY,<version>,<TIPO>,clave=valor,clave=valor,...`, mezclado con texto libre del
runtime. Una captura puede empezar a mitad de línea, de modo que dos registros queden
pegados en una sola línea; en ese caso se parten y se anotan como anomalías.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

_RE_INICIO = re.compile(r"NY,(\d+),")
_RE_INT = re.compile(r"^-?\d+$")
_RE_FLOAT = re.compile(r"^-?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?$")
# Claves que siempre son texto: un hex o un hash puede estar formado solo por dígitos.
_CLAVES_TEXTO = {"hex", "dir", "idf", "compilador"}


@dataclass
class RegistroNY:
    version: int
    tipo: str
    campos: dict[str, int | float | str]
    linea: int
    crudo: str
    anomalias: list[str] = field(default_factory=list)


@dataclass
class LineaTexto:
    linea: int
    texto: str


def _es_clave_texto(clave: str) -> bool:
    return (clave in _CLAVES_TEXTO or clave.startswith("sha256")
            or clave.endswith("git") or clave.endswith("commit"))


def _convertir(clave: str, valor: str) -> int | float | str:
    if _es_clave_texto(clave):
        return valor
    if _RE_INT.match(valor):
        return int(valor)
    if _RE_FLOAT.match(valor) and ("." in valor or "e" in valor.lower()):
        return float(valor)
    return valor


def _parsear_registro(fragmento: str, version: int, n: int, anomalias: list[str]) -> RegistroNY:
    partes = fragmento.split(",")
    # partes[0]="NY", partes[1]=version, partes[2]=TIPO
    tipo = partes[2] if len(partes) > 2 else ""
    campos: dict[str, int | float | str] = {}
    for p in partes[3:]:
        if "=" not in p:
            anomalias.append(f"campo_sin_igual:{p}")
            continue
        k, v = p.split("=", 1)
        campos[k] = _convertir(k, v)
    return RegistroNY(version, tipo, campos, n, fragmento, anomalias)


def parsear_linea(texto: str, n: int) -> list[RegistroNY | LineaTexto]:
    """Analiza una línea; si contiene varios `NY,<v>,` la parte en cada aparición."""
    texto = texto.rstrip("\r")
    inicios = [m for m in _RE_INICIO.finditer(texto)]
    if not inicios:
        return [LineaTexto(n, texto)]
    salida: list[RegistroNY | LineaTexto] = []
    if inicios[0].start() > 0:
        salida.append(LineaTexto(n, texto[:inicios[0].start()]))
    for i, m in enumerate(inicios):
        fin = inicios[i + 1].start() if i + 1 < len(inicios) else len(texto)
        anomalias: list[str] = []
        if i + 1 < len(inicios):
            anomalias.append("truncado_por_intercalado")
        if i > 0 or m.start() > 0:
            anomalias.append("intercalado")
        salida.append(_parsear_registro(texto[m.start():fin], int(m.group(1)), n, anomalias))
    return salida


class LectorNY:
    """Lector incremental: guarda la línea parcial hasta recibir `\\n`."""

    def __init__(self):
        self._pendiente = ""
        self._n = 0

    def alimentar(self, texto: str) -> list[RegistroNY | LineaTexto]:
        self._pendiente += texto
        *completas, self._pendiente = self._pendiente.split("\n")
        salida: list[RegistroNY | LineaTexto] = []
        for lin in completas:
            self._n += 1
            salida.extend(parsear_linea(lin, self._n))
        return salida

    def cerrar(self) -> list[RegistroNY | LineaTexto]:
        """Vacía la línea parcial pendiente (si la hay)."""
        if not self._pendiente:
            return []
        self._n += 1
        salida = parsear_linea(self._pendiente, self._n)
        self._pendiente = ""
        return salida


class Registro:
    """Resultado de analizar un archivo completo."""

    def __init__(self, items: list[RegistroNY | LineaTexto]):
        self.registros = [x for x in items if isinstance(x, RegistroNY)]
        self.texto = [x for x in items if isinstance(x, LineaTexto)]

    def anomalias(self) -> list[tuple[int, str, str]]:
        """Lista de (línea, tipo, anomalía)."""
        return [(r.linea, r.tipo, a) for r in self.registros for a in r.anomalias]

    def por_tipo(self, tipo: str) -> list[RegistroNY]:
        return [r for r in self.registros if r.tipo == tipo]

    def tabla(self, tipo: str) -> list[dict]:
        return [{"linea": r.linea, **r.campos} for r in self.por_tipo(tipo)]

    def tipos(self) -> dict[str, int]:
        cuenta: dict[str, int] = {}
        for r in self.registros:
            cuenta[r.tipo] = cuenta.get(r.tipo, 0) + 1
        return dict(sorted(cuenta.items()))

    def tiempos(self) -> list[dict]:
        return self.tabla("TIEMPO")

    def operadores(self, modelo: str, ciclo: int):
        """Devuelve (lista [(indice, op, ciclos)] ordenada, comprobación vs OP_TOTAL)."""
        ops = sorted(
            (r.campos["indice"], r.campos["op"], r.campos["ciclos"])
            for r in self.por_tipo("OP")
            if r.campos.get("modelo") == modelo and r.campos.get("ciclo") == ciclo)
        totales = [r for r in self.por_tipo("OP_TOTAL")
                   if r.campos.get("modelo") == modelo and r.campos.get("ciclo") == ciclo]
        suma = sum(o[2] for o in ops)
        total = totales[0].campos.get("ciclos") if totales else None
        return ops, {"suma": suma, "total": total, "n_ops": len(ops),
                     "operadores_declarados": totales[0].campos.get("operadores") if totales else None,
                     "coincide": total is not None and suma == total}

    def datos(self, modelo: str, ciclo: int) -> bytes:
        """Reconstruye los bytes de las líneas DATOS; lanza ValueError si faltan tramos o se solapan."""
        frag = sorted(
            (r for r in self.por_tipo("DATOS")
             if r.campos.get("modelo") == modelo and r.campos.get("ciclo") == ciclo),
            key=lambda r: r.campos.get("offset", -1))
        if not frag:
            raise ValueError(f"sin líneas DATOS para {modelo} ciclo {ciclo}")
        esperado = 0
        trozos = []
        for r in frag:
            off, nb, hx = r.campos.get("offset"), r.campos.get("bytes"), r.campos.get("hex")
            if not isinstance(off, int) or not isinstance(nb, int) or not isinstance(hx, str):
                raise ValueError(f"DATOS mal formado en la línea {r.linea}")
            try:
                b = bytes.fromhex(hx)
            except ValueError as e:
                raise ValueError(f"hex inválido en la línea {r.linea}: {e}") from None
            if len(b) != nb:
                raise ValueError(f"línea {r.linea}: bytes={nb} pero hex aporta {len(b)}")
            if off < esperado:
                raise ValueError(f"solape en offset {off} (línea {r.linea})")
            if off > esperado:
                raise ValueError(f"falta el tramo [{esperado}, {off}) (línea {r.linea})")
            trozos.append(b)
            esperado = off + nb
        return b"".join(trozos)


def analizar_texto(texto: str) -> Registro:
    lector = LectorNY()
    items = lector.alimentar(texto) + lector.cerrar()
    return Registro(items)


def leer_registro(ruta) -> Registro:
    texto = Path(ruta).read_bytes().decode("utf-8", errors="replace")
    return analizar_texto(texto)


def exportar(ruta, salida) -> dict:
    """Escribe un CSV por tipo y `resumen.json`; devuelve el resumen."""
    ruta, salida = Path(ruta), Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    reg = leer_registro(ruta)
    for tipo in reg.tipos():
        filas = reg.tabla(tipo)
        cols = ["linea"] + sorted({k for f in filas for k in f if k != "linea"})
        with open(salida / f"{tipo}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(filas)
    resumen = {
        "archivo": ruta.name,
        "sha256_entrada": hashlib.sha256(ruta.read_bytes()).hexdigest(),
        "recuento_por_tipo": reg.tipos(),
        "lineas_texto": len(reg.texto),
        "anomalias": [{"linea": l, "tipo": t, "anomalia": a} for l, t, a in reg.anomalias()],
    }
    (salida / "resumen.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
    return resumen


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Analiza un registro de texto NY,1.")
    p.add_argument("archivo")
    p.add_argument("--salida", required=True, help="directorio de salida (CSV por tipo y resumen.json)")
    a = p.parse_args(argv)
    r = exportar(a.archivo, a.salida)
    print(f"{r['archivo']}: {sum(r['recuento_por_tipo'].values())} registros, "
          f"{r['lineas_texto']} líneas de texto, {len(r['anomalias'])} anomalías")
    for t, c in r["recuento_por_tipo"].items():
        print(f"  {t}: {c}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
