"""Simulación independiente de la inferencia por parches (MCUNetV2) desde el grafo TFLite.

Técnica reproducida (no es propia): Lin et al., «MCUNetV2: Memory-Efficient Patch-based
Inference for Tiny Deep Learning», NeurIPS 2021, implementada en TinyEngine
(mit-han-lab/tinyengine). La etapa inicial de la red (operadores 1..split) se ejecuta parche a
parche sobre una rejilla n x n de la salida de esa etapa. Solo se guarda la activación de un
parche más el búfer completo de salida de la etapa; el resto de la red va capa a capa. El
solapamiento de los parches (halo del campo receptivo) obliga a recalcular parte de la etapa.

Modelo (todas las cifras son de planificación en host, no mediciones en un MCU):
- split = índice (desde 1) del operador TFLite cuya salida cierra la etapa; split = 0 es la
  ejecución capa a capa sin parches.
- Tensores que cruzan el corte (producidos en la etapa y consumidos después, o salidas del
  modelo) se guardan completos durante toda la etapa. El tensor del paso split es el
  principal; los demás se reparten en n x n con la misma regla.
- Reparto exacto (modelo base): eje H y eje W en n intervalos [a, b) con a_i = i*D//n, y el halo
  se recorta en los bordes del tensor. Reparto `uniforme` (emulación de TinyEngine): todos los
  parches miden D//n (PatchBasedUtil.py:30) y el halo no se recorta (InputResizer.py:151-158).
- Propagación hacia atrás de intervalos por eje (conv, depthwise y pooling con padding de
  TFLite; PAD desplaza; elementwise conserva; unión si hay varios consumidores).
- Memoria de la etapa por parche: liveness restringida a la etapa con los bytes del parche
  (formas recortadas) + búferes completos de los tensores que cruzan. La entrada del modelo
  se cuenta completa (`completa`) o solo el parche (`por_parche`).
- Políticas de alias (POLITICAS_DEF): `ninguna`; `convencion_tinyengine` (PAD compatible
  fusionado, depthwise in situ con temporal de un canal, omisión de QUANTIZE/DEQUANTIZE/RESHAPE,
  con las mismas reglas que analizar_tflite.pico_politica); `arquitectonica` (además: todo PAD
  espacial fusionado y ADD residual fusionado con la convolución de proyección, que escribe
  sobre el búfer del atajo); `analitica_mcunetv2` (la de `arquitectonica` sin el temporal de la
  depthwise, que es la convención del perfilado analítico del paper); `emulacion_tinyengine`
  (la de TinyEngine sin el temporal, que TinyEngine reserva fuera de la arena, en el búfer
  im2col: depthwiseConv2d.py:115-118 y GeneralMemoryScheduler.py:248). En la etapa no se
  fusiona ni se hace in situ ningún operador cuya salida cruza el corte.
- Pico = max(pico de la etapa, pico capa a capa de los pasos split+1..N).
- MAC de la etapa = suma sobre parches de MAC_op * area_salida_requerida / area_salida_completa,
  con el reparto exacto (cómputo redundante del halo) y con el uniforme de TinyEngine.

Prueba de regresión: sin parches (split = 0) debe reproducir pico_logico_B y
pico_convencion_tinyengine_B de results/modelos/tinyai-tflite-auditado/comparacion.csv.

Uso (entorno .tflite-venv, TensorFlow 2.15), desde la raíz del repositorio:
    python -I scripts/vision/simular_parches.py regresion --comparacion <csv> --raiz <raíz NEUROYAMS-LAB> --manifiesto <csv> --salida <dir>
    python -I scripts/vision/simular_parches.py simular --salida <dir> --raiz ... --manifiesto <csv>
    python -I scripts/vision/simular_parches.py contraste --salida <dir> --raiz ... --manifiesto <csv> --tinyengine <csv>
    python -I scripts/vision/simular_parches.py mbv2-paper --salida <dir> [--modelo <tflite en caché>]
"""
import argparse
import csv
import gzip
import io
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analizar_tflite as at  # noqa: E402  (se reutilizan funciones; no se modifica)
from tensorflow.lite.tools import flatbuffer_utils  # noqa: E402

# pads: None | "te" (compatibles con TinyEngine) | "esp" (todo PAD espacial ante convoluciones);
# dw: depthwise in situ; temporal: canal temporal de la depthwise in situ dentro de la arena;
# omitir: QUANTIZE/DEQUANTIZE/RESHAPE sin memoria (SKIP_OPs de TinyEngine);
# add: ADD residual fusionado con la convolución que produce uno de sus operandos.
POLITICAS_DEF = {
    "ninguna": dict(pads=None, dw=False, temporal=False, omitir=False, add=False),
    "convencion_tinyengine": dict(pads="te", dw=True, temporal=True, omitir=True, add=False),
    "convencion_tinyengine_pad_espacial": dict(pads="esp", dw=True, temporal=True, omitir=True, add=False),
    "arquitectonica": dict(pads="esp", dw=True, temporal=True, omitir=True, add=True),
    "analitica_mcunetv2": dict(pads="esp", dw=True, temporal=False, omitir=True, add=True),
    "emulacion_tinyengine": dict(pads="te", dw=True, temporal=False, omitir=True, add=False),
}
POLITICAS = ("ninguna", "convencion_tinyengine", "arquitectonica")
ENTRADAS = ("completa", "por_parche")
ELEMENTWISE = {"ADD", "SUB", "MUL", "RELU", "RELU6", "LOGISTIC", "TANH", "HARD_SWISH", "LEAKY_RELU", "PRELU",
               "QUANTIZE", "DEQUANTIZE", "CAST", "ELU", "MAXIMUM", "MINIMUM", "ABS", "NEG", "CONCATENATION"}
VENTANA = {"CONV_2D", "DEPTHWISE_CONV_2D", "AVERAGE_POOL_2D", "MAX_POOL_2D"}
OMITIDOS = {"QUANTIZE", "DEQUANTIZE", "RESHAPE"}
SIN_EMULACION = dict(uniforme=False, renombrado=False, cruce_parche=False, add_completo=False, alinear=False)


def alinear4(b):
    """Redondeo a múltiplos de 4 B, como tensor.len() de TinyEngine (basic_utils.py:229-233)."""
    return -(-b // 4) * 4


# --------------------------------------------------------------------------------------
# Carga del grafo (mismas convenciones que analizar_tflite.analizar)
# --------------------------------------------------------------------------------------
class Grafo:
    def __init__(self, ruta):
        modelo = flatbuffer_utils.read_model(str(ruta))
        assert len(modelo.subgraphs) == 1
        sg = modelo.subgraphs[0]
        self.formas = {i: [int(d) for d in (t.shape if t.shape is not None else [])] for i, t in enumerate(sg.tensors)}
        tipos = {i: at.NOMBRES_TIPO.get(t.type, str(t.type)) for i, t in enumerate(sg.tensors)}
        self.tam = {i: int(np.ceil(np.prod(self.formas[i] or [1]) * at.BYTES_TIPO.get(tipos[i], 4))) for i in self.formas}
        constante = {i: bool(modelo.buffers[t.buffer].data is not None and len(modelo.buffers[t.buffer].data))
                     for i, t in enumerate(sg.tensors)}
        self.entradas, self.salidas = list(sg.inputs), list(sg.outputs)
        self.productor, self.consumidores = {}, defaultdict(list)
        for i in self.entradas:
            self.productor[i] = 0
        self.io_pasos, self.par, self.info_pad, self.multiplicador, nucleo = [], {}, {}, {}, {}
        self.mac_op = {}
        self.axis_concat = {}
        for paso, op in enumerate(sg.operators, start=1):
            nop = at.codigo_op(modelo, op)
            ent = [int(x) for x in op.inputs if x >= 0]
            sal = [int(x) for x in op.outputs]
            for x in ent:
                self.consumidores[x].append(paso)
            for x in sal:
                self.productor[x] = paso
            act = [x for x in ent if not constante[x]]
            self.io_pasos.append((nop, act, sal))
            self.mac_op[paso] = at.mac(nop, ent, sal, self.formas)
            o = at.opciones(op)
            if nop in VENTANA:
                kh, kw = (self.formas[ent[1]][1:3] if nop in ("CONV_2D", "DEPTHWISE_CONV_2D")
                          else (o.get("filtro_h", 1), o.get("filtro_w", 1)))
                self.par[paso] = dict(k=(kh, kw), s=(o.get("stride_h", 1), o.get("stride_w", 1)),
                                      d=(o.get("dilatacion_h", 1), o.get("dilatacion_w", 1)), pad=o.get("padding"))
                nucleo[paso] = [kh, kw]
            if nop == "DEPTHWISE_CONV_2D":
                self.multiplicador[paso] = o.get("multiplicador", 1)
            if nop in ("PAD", "PADV2"):
                t_pad = sg.tensors[op.inputs[1]]
                datos = modelo.buffers[t_pad.buffer].data
                dt = np.int64 if t_pad.type == 4 else np.int32
                self.info_pad[paso] = np.frombuffer(np.asarray(datos, np.uint8).tobytes(), dtype=dt).reshape(-1, 2)
            if nop == "CONCATENATION":
                self.axis_concat[paso] = op.builtinOptions.axis if op.builtinOptions is not None else None
        self.N = len(sg.operators)
        # Un tensor float de 4 B por elemento se omite en la convención de TinyEngine (SKIP_OPs).
        self.es4B = {t: self.tam[t] == 4 * int(np.prod(self.formas[t] or [1])) for t in self.formas}
        # Clasificación de PAD compatibles con TinyEngine (idéntica a analizar_tflite.analizar).
        self.pads_te = set()
        for paso_p, pp_ in self.info_pad.items():
            y = self.io_pasos[paso_p - 1][2][0]
            cons = self.consumidores[y]
            espacial = not pp_[0].any() and not pp_[3].any()
            a_conv = bool(cons) and all(self.io_pasos[c - 1][0] in ("CONV_2D", "DEPTHWISE_CONV_2D") for c in cons)
            if espacial and a_conv:
                kh, kw = nucleo[cons[0]]
                if cons == [paso_p + 1] and kh == kw and (pp_[1] == kh // 2).all() and (pp_[2] == kh // 2).all():
                    self.pads_te.add(paso_p)
        # PAD espaciales cuyo único tipo de consumidor son convoluciones (requiere padding explícito asimétrico).
        self.pads_esp = set()
        for paso_p, pp_ in self.info_pad.items():
            y = self.io_pasos[paso_p - 1][2][0]
            cons = self.consumidores[y]
            if (not pp_[0].any() and not pp_[3].any() and cons
                    and all(self.io_pasos[c - 1][0] in ("CONV_2D", "DEPTHWISE_CONV_2D") for c in cons)):
                self.pads_esp.add(paso_p)
        self.mac_total = sum(self.mac_op.values())
        self._grupos, self._perfil_full, self._pns = {}, {}, None

    # ---------------------------------------------------------------- agrupación por política
    def grupos(self, politica, bloqueados=frozenset()):
        """Alias de buffers según la política (para las de TinyEngine, misma lógica que pico_politica).

        `bloqueados`: pasos cuya salida cruza el corte; no se fusionan ni se hacen in situ.
        Devuelve (lista de (miembros, inicio, fin), sin_bytes, pasos_dw_in_situ).
        """
        clave = (politica, frozenset(bloqueados))
        if clave in self._grupos:
            return self._grupos[clave]
        d = POLITICAS_DEF[politica]
        pads = {None: set(), "te": self.pads_te, "esp": self.pads_esp}[d["pads"]]
        alias, miembros, sin_bytes, dw_pasos = {}, {}, set(), []

        def raiz(t):
            while t in alias:
                t = alias[t]
            return t

        def unir(hijo, padre):
            r = raiz(padre)
            alias[hijo] = r
            miembros.setdefault(r, {r}).add(hijo)

        def ultimo(r):
            return max((self.N + 1) if m in self.salidas else max(self.consumidores[m] or [self.productor[m]])
                       for m in miembros.get(r, {r}))

        for paso, (nop, act, sal) in enumerate(self.io_pasos, start=1):
            if not act or not sal:
                continue
            x, y = act[0], sal[0]
            if d["omitir"] and nop in OMITIDOS:
                unir(y, x)
                for t in (x, y):
                    if self.es4B[t]:
                        sin_bytes.add(t)
            elif paso in pads and paso not in bloqueados and x not in self.salidas:
                unir(y, x)
                sin_bytes.add(y)
            elif (d["dw"] and nop == "DEPTHWISE_CONV_2D" and paso not in bloqueados
                  and self.multiplicador.get(paso, 1) == 1 and raiz(x) not in self.entradas
                  and ultimo(raiz(x)) == paso):
                unir(y, x)
                dw_pasos.append((paso, y))
            elif d["add"] and nop == "ADD" and len(act) == 2 and paso not in bloqueados and y not in self.salidas:
                # ADD residual fusionado: la convolución que produce u escribe u + x sobre el búfer del
                # atajo x (lectura y escritura en la misma posición), y la salida del ADD es ese búfer.
                for u, xs in ((act[0], act[1]), (act[1], act[0])):
                    pu = self.productor.get(u, 0)
                    if (pu >= 1 and self.io_pasos[pu - 1][0] == "CONV_2D" and pu not in bloqueados
                            and self.consumidores[u] == [paso] and u not in self.salidas
                            and self.formas[u] == self.formas[xs] == self.formas[y]
                            and self.tam[u] == self.tam[xs] == self.tam[y]
                            and raiz(xs) not in self.entradas and xs not in self.salidas
                            and ultimo(raiz(xs)) == paso
                            and all(raiz(e) != raiz(xs) for e in self.io_pasos[pu - 1][1])):
                        unir(u, xs)
                        unir(y, xs)
                        break
        gr = defaultdict(list)
        for t in self.productor:
            gr[raiz(t)].append(t)
        lista = [(ms, min(self.productor[m] for m in ms), ultimo(r)) for r, ms in gr.items()]
        res = (lista, sin_bytes, dw_pasos)
        self._grupos[clave] = res
        return res

    def bytes_temporal(self, y, area=None):
        """Temporal de un canal de salida de una depthwise in situ (área completa o del parche)."""
        bpe = self.tam[y] // max(1, int(np.prod(self.formas[y])))
        return (self.formas[y][1] * self.formas[y][2] if area is None else area) * bpe

    def perfil_completo(self, politica, bloqueados=frozenset(), alinear=False):
        """Memoria por paso (0..N) capa a capa con los bytes completos."""
        clave = (politica, frozenset(bloqueados), alinear)
        if clave in self._perfil_full:
            return self._perfil_full[clave]
        lista, sin_bytes, dw_pasos = self.grupos(politica, bloqueados)
        diff = np.zeros(self.N + 3, dtype=np.int64)
        for ms, ini, fin in lista:
            b = max([(alinear4(self.tam[m]) if alinear else self.tam[m]) for m in ms if m not in sin_bytes] or [0])
            diff[ini] += b
            diff[min(fin, self.N) + 1] -= b
        perfil = np.cumsum(diff)[: self.N + 1]
        if POLITICAS_DEF[politica]["temporal"]:
            for paso, y in dw_pasos:
                perfil[paso] += self.bytes_temporal(y)
        self._perfil_full[clave] = perfil
        return perfil

    def pico_sin_parches(self, politica):
        p = self.perfil_completo(politica)
        return int(p.max()), int(p.argmax())

    # ---------------------------------------------------------------- validez de la etapa
    def primer_no_soportado(self):
        """Primer paso cuya operación no se puede propagar por intervalos (0 si ninguno)."""
        if self._pns is None:
            self._pns = self._primer_no_soportado()
        return self._pns

    def _primer_no_soportado(self):
        for paso, (nop, act, sal) in enumerate(self.io_pasos, start=1):
            if not sal:
                return paso, nop
            ys = self.formas[sal[0]]
            if nop in VENTANA or nop in ("PAD", "PADV2") or nop in ELEMENTWISE:
                if len(ys) != 4 or any(len(self.formas[x]) != 4 for x in act):
                    return paso, nop + " (rango != 4)"
                if nop in ELEMENTWISE:
                    if any(self.formas[x][1:3] != ys[1:3] for x in act):
                        return paso, nop + " (difusión espacial)"
                    if nop == "CONCATENATION" and self.axis_concat.get(paso) not in (-1, 3):
                        return paso, "CONCATENATION (eje espacial)"
                    if len(sal) != 1:
                        return paso, nop + " (varias salidas)"
                if nop in VENTANA and self.par[paso]["pad"] not in ("SAME", "VALID"):
                    return paso, nop + " (padding desconocido)"
            else:
                return paso, nop
        return 0, ""

    def cruzan(self, s):
        """Tensores producidos en los pasos 1..s (o entradas) que se necesitan después."""
        res = []
        for t, p in self.productor.items():
            if p <= s and (any(c > s for c in self.consumidores[t]) or t in self.salidas):
                res.append(t)
        return sorted(res)

    def corte_valido(self, s, n):
        """Corte dentro del límite soportado; el tensor principal cruza y los de cruce tienen al menos n filas y columnas."""
        primero_malo = self.primer_no_soportado()[0]
        if s >= self.N or (primero_malo and s >= primero_malo):
            return False  # la etapa no puede contener operadores globales ni llegar al último operador
        cruce = self.cruzan(s)
        main = self.io_pasos[s - 1][2][0]
        return main in cruce and all(len(self.formas[c]) == 4 and min(self.formas[c][1:3]) >= n for c in cruce)


# --------------------------------------------------------------------------------------
# Propagación de intervalos
# --------------------------------------------------------------------------------------
def reparto(D, n, uniforme=False):
    """Intervalos de salida de los n parches en un eje (exacto: cubre D; uniforme: D//n, como TinyEngine)."""
    if uniforme:
        g = D // n
        return [(i * g, (i + 1) * g) for i in range(n)]
    return [(i * D // n, (i + 1) * D // n) for i in range(n)]


def pad_antes(h_in, h_out, k, s, d, modo):
    """Relleno superior/izquierdo de TFLite (SAME reparte total//2 antes; VALID no rellena)."""
    if modo == "VALID":
        return 0
    total = max((h_out - 1) * s + (k - 1) * d + 1 - h_in, 0)
    return total // 2


def union(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return (min(a[0], b[0]), max(a[1], b[1]))


def intervalo_entrada(g, paso, x, y, eje, ab, uniforme=False):
    """Intervalo de x que necesita el operador `paso` para producir el intervalo `ab` de y (eje 1=H, 2=W).

    Con `uniforme` el intervalo no se recorta a [0, D): el relleno se cuenta como parte del parche,
    como hace TinyEngine al redimensionar cada capa como VALID sobre el parche (InputResizer.py:151-158).
    """
    nop = g.io_pasos[paso - 1][0]
    a, b = ab
    h_in, h_out = g.formas[x][eje], g.formas[y][eje]
    if nop in VENTANA:
        p = g.par[paso]
        i = eje - 1
        k, s, d = p["k"][i], p["s"][i], p["d"][i]
        ant = pad_antes(h_in, h_out, k, s, d, p["pad"])
        ini, fin = a * s - ant, (b - 1) * s - ant + (k - 1) * d + 1
    elif nop in ("PAD", "PADV2"):
        pb = int(g.info_pad[paso][eje][0])
        ini, fin = a - pb, b - pb
    else:
        ini, fin = a, b
    if not uniforme:
        ini, fin = max(ini, 0), min(fin, h_in)
    return (ini, fin) if fin > ini else None


def propagar(g, s, n, eje, cruce, uniforme=False):
    """Intervalos requeridos por tensor y por índice de parche en un eje. need[t][i] = (a, b) o None."""
    need = {}
    for c in cruce:
        need[c] = list(reparto(g.formas[c][eje], n, uniforme))
    for paso in range(s, 0, -1):
        nop, act, sal = g.io_pasos[paso - 1]
        y = sal[0]
        if y not in need:
            continue  # operador sin consumidores en la etapa (no se calcula)
        for x in act:
            nx = need.setdefault(x, [None] * n)
            for i in range(n):
                if need[y][i] is not None:
                    nx[i] = union(nx[i], intervalo_entrada(g, paso, x, y, eje, need[y][i], uniforme))
    return need


# --------------------------------------------------------------------------------------
# Evaluación de un (split, n)
# --------------------------------------------------------------------------------------
def longitudes(need, t, n):
    return np.array([(0 if iv is None else iv[1] - iv[0]) for iv in need.get(t, [None] * n)], dtype=np.int64)


def mac_etapa(g, s, n, cruce, uniforme):
    """MAC de la etapa ejecutada por parches (suma de áreas de salida requeridas por operador)."""
    nh, nw = propagar(g, s, n, 1, cruce, uniforme), propagar(g, s, n, 2, cruce, uniforme)
    total = 0.0
    for p in range(1, s + 1):
        y = g.io_pasos[p - 1][2][0]
        if g.mac_op[p] and y in nh:
            total += g.mac_op[p] * longitudes(nh, y, n).sum() * longitudes(nw, y, n).sum() / (g.formas[y][1] * g.formas[y][2])
    return total


def evaluar_etapa(g, s, n, base_cache, politicas=POLITICAS, emul=SIN_EMULACION, entradas=ENTRADAS, con_mac=True,
                  primera_capa_te=False):
    """Devuelve filas (una por política y modo de entrada) para el corte s y la rejilla n x n.

    `emul` activa por separado convenciones de TinyEngine (no forman parte del modelo base):
    - `uniforme`: parches D//n sin recorte del halo (PatchBasedUtil.py:30-39, InputResizer.py:151-158);
    - `renombrado`: efectos de desligar la entrada de la capa split (InputResizer.py:173-178). El parche
      de salida de la última capa de la etapa conserva su propio búfer, que sin consumidores vive hasta
      el final de la red (GeneralMemoryScheduler.py:199-214; hasta la capa 0 si es la primera capa,
      `primera_capa_te`); los consumidores posteriores del tensor de corte distintos del primero leen ese
      parche; el búfer completo vive hasta el final de la red, salvo que el primer consumidor sea una
      depthwise in situ: entonces su salida recibe un búfer propio y el completo vive hasta los lectores
      de esa salida (GeneralMemoryScheduler.py:79-97, 167-196, 199-226: el búfer se reserva en esa misma
      capa, sus lectores se buscan desde la capa siguiente y la propagación del alias empieza en :230);
    - `cruce_parche`: los demás tensores que cruzan el corte conservan el tamaño del parche, porque solo
      se desliga la entrada de la capa split;
    - `add_completo`: la salida de un ADD de la etapa conserva el tamaño completo, porque patchResize
      solo redimensiona las entradas del ADD (InputResizer.py:159-165);
    - `alinear`: tamaños redondeados a múltiplos de 4 B (basic_utils.py:229-233).
    """
    uni, al = emul["uniforme"], emul["alinear"]
    renombrado, cruce_parche = emul.get("renombrado", False), emul.get("cruce_parche", False)
    cruce = g.cruzan(s)
    main = g.io_pasos[s - 1][2][0]
    need_h = propagar(g, s, n, 1, cruce, uni)
    need_w = propagar(g, s, n, 2, cruce, uni)
    tensores = [t for t in need_h]
    area, ppix = {}, {}
    for t in tensores:
        hw = g.formas[t][1] * g.formas[t][2]
        ppix[t] = g.tam[t] // hw
        assert ppix[t] * hw == g.tam[t]
        area[t] = np.outer(longitudes(need_h, t, n), longitudes(need_w, t, n)).ravel()
    P = n * n
    entrada_en_cruce = any(t in g.entradas for t in cruce)
    bloq = frozenset(p for p in range(1, s + 1)
                     if g.io_pasos[p - 1][1] and g.io_pasos[p - 1][2] and g.io_pasos[p - 1][2][0] in cruce)
    comunes = dict(split=s, operador_split=g.io_pasos[s - 1][0], forma_salida_etapa=str(g.formas[main]),
                   n_tensores_cruce=len(cruce), bytes_cruce_B=sum(g.tam[t] for t in cruce),
                   entrada_cruza=entrada_en_cruce)
    if con_mac:
        mac_comp = sum(g.mac_op[p] for p in range(1, s + 1))
        mac_ex = mac_etapa(g, s, n, cruce, False)
        mac_un = mac_etapa(g, s, n, cruce, True)
        comunes.update(mac_etapa_completa=mac_comp, mac_etapa_parches=round(mac_ex, 1),
                       mac_etapa_parches_uniforme=round(mac_un, 1),
                       sobrecarga_mac_etapa=(round(mac_ex / mac_comp - 1, 6) if mac_comp else 0.0),
                       sobrecarga_mac_total=round((mac_ex - mac_comp) / g.mac_total, 6) if g.mac_total else 0.0,
                       sobrecarga_mac_etapa_uniforme=(round(mac_un / mac_comp - 1, 6) if mac_comp else 0.0),
                       sobrecarga_mac_total_uniforme=(round((mac_un - mac_comp) / g.mac_total, 6)
                                                      if g.mac_total else 0.0))
    ajuste = (lambda b: alinear4(b)) if al else (lambda b: b)
    parche = {t: np.array([ajuste(int(v)) for v in ppix[t] * area[t]], dtype=np.int64) for t in tensores}
    if emul.get("add_completo", False):
        for t in tensores:
            if 1 <= g.productor[t] <= s and g.io_pasos[g.productor[t] - 1][0] == "ADD":
                parche[t] = np.full(P, ajuste(g.tam[t]), dtype=np.int64)
    # Tensores de cruce que se guardan completos (con `cruce_parche`, solo el principal).
    completos = {main} if cruce_parche else set(cruce)
    posteriores = sorted(c for c in g.consumidores[main] if c > s)
    dw_en_s = g.io_pasos[s - 1][0] == "DEPTHWISE_CONV_2D" and g.multiplicador.get(s, 1) == 1
    primero = posteriores[0] if posteriores else None
    # La capa split de TinyEngine es el primer consumidor que no es un PAD fusionado ni una conversión omitida.
    while (primero is not None and (g.io_pasos[primero - 1][0] in OMITIDOS or primero in g.pads_te)
           and len(g.consumidores[g.io_pasos[primero - 1][2][0]]) == 1):
        primero = g.consumidores[g.io_pasos[primero - 1][2][0]][0]
    dw_primero = (renombrado and primero is not None and g.io_pasos[primero - 1][0] == "DEPTHWISE_CONV_2D"
                  and g.multiplicador.get(primero, 1) == 1)
    bloq_g = bloq | {primero} if dw_primero else bloq
    filas = []
    for politica in politicas:
        lista, sin_bytes, dw_pasos = g.grupos(politica, bloq_g)
        temporal = POLITICAS_DEF[politica]["temporal"]
        fin_grupo = {m: fin for ms, ini, fin in lista for m in ms}
        tam_grupo = {m: max([ajuste(g.tam[x]) for x in ms if x not in sin_bytes] or [0]) for ms, ini, fin in lista
                     for m in ms}
        # Pico del resto (pasos s+1..N) con los bytes completos y el mismo agrupamiento.
        perfil = g.perfil_completo(politica, bloq_g, al).copy()

        def sumar(a, b, v):
            if a <= b:
                perfil[a:min(b, g.N) + 1] += v
        if renombrado:
            # Búfer completo del corte: TinyEngine busca sus lectores desde la capa siguiente a la capa
            # split (GeneralMemoryScheduler.py:207, antes de fijar el inicio en 0 en :226) y, sin lectores,
            # lo mantiene hasta el final de la red (:203-204). Solo si la capa split es una depthwise in
            # situ sus lectores heredan el nombre del búfer completo (:91-97) y lo liberan antes.
            fin_main = fin_grupo[main]
            fin_te = fin_grupo[g.io_pasos[primero - 1][2][0]] if dw_primero else g.N
            if fin_te < fin_main:
                sumar(fin_te + 1, fin_main, -ajuste(g.tam[main]))
            elif fin_te > fin_main:
                sumar(fin_main + 1, fin_te, ajuste(g.tam[main]))
            # Búfer del parche de salida (o de la entrada de una depthwise in situ en s).
            otros = posteriores[1:]
            t_p = g.io_pasos[s - 1][1][0] if dw_en_s else main
            if t_p in parche:
                fin_p = otros[-1] if otros else (s if (primera_capa_te or dw_en_s) else g.N)
                sumar(s + 1, fin_p, int(parche[t_p].max()))
        if cruce_parche:
            for t in cruce:
                if t != main and t not in g.entradas and t in parche and tam_grupo[t] == ajuste(g.tam[t]):
                    sumar(s + 1, fin_grupo[t], int(parche[t].max()) - ajuste(g.tam[t]))
        pico_resto = int(perfil[s + 1:].max()) if s < g.N else 0
        for modo in entradas:
            A = {}
            for t in tensores:
                full = (t in completos) or (modo == "completa" and t in g.entradas)
                A[t] = np.full(P, ajuste(g.tam[t]), dtype=np.int64) if full else parche[t]
            ini_g, fin_g, tam_g = [], [], []
            for ms, ini, fin in lista:
                ms_e = [m for m in ms if m in need_h]  # miembros de la etapa (con intervalos)
                if not ms_e:
                    continue
                ini_e = 0 if any(m in completos for m in ms_e) else min(g.productor[m] for m in ms_e)
                ms_b = [m for m in ms_e if m not in sin_bytes]
                tam_g.append(np.max([A[m] for m in ms_b], axis=0) if ms_b else np.zeros(P, dtype=np.int64))
                ini_g.append(ini_e)
                fin_g.append(min(fin, s))
            pasos = np.arange(s + 1)[:, None]
            M = ((np.array(ini_g)[None, :] <= pasos) & (pasos <= np.array(fin_g)[None, :])).astype(np.int64)
            perf = M @ np.array(tam_g)  # (s+1) x P
            if temporal:
                for paso, y in dw_pasos:
                    if paso <= s and y in need_h:
                        perf[paso] += np.array([g.bytes_temporal(y, int(a)) for a in area[y]], dtype=np.int64)
            if renombrado and not dw_en_s:
                # El parche de salida de la última capa de la etapa tiene búfer propio además del completo
                # (una depthwise in situ escribe sobre su entrada y no reserva salida propia).
                perf[s] += parche[main]
            pico_etapa = int(perf.max())
            paso_pico = int(np.unravel_index(perf.argmax(), perf.shape)[0])
            base, _ = base_cache[politica]
            pico = max(pico_etapa, pico_resto)
            filas.append(dict(politica=politica, entrada=modo, pico_B=pico, pico_etapa_B=pico_etapa,
                              pico_resto_B=pico_resto, paso_pico_etapa=paso_pico,
                              pico_capa_a_capa_B=base, reduccion_pct=round(100 * (1 - pico / base), 3)))
    return [dict(comunes, **f) for f in filas]


def simular_modelo(nombre, g, ns=(2, 3, 4)):
    base_cache = {pol: g.pico_sin_parches(pol) for pol in POLITICAS}
    primero_malo, op_malo = g.primer_no_soportado()
    limite = (primero_malo - 1) if primero_malo else g.N
    limite = min(limite, g.N - 1)
    filas = []
    invalidos = []
    for n in ns:
        for s in range(1, limite + 1):
            if not g.corte_valido(s, n):
                invalidos.append((n, s))
                continue
            for f in evaluar_etapa(g, s, n, base_cache):
                filas.append(dict(modelo=nombre, n_patches=n, **f))
    return filas, dict(primer_no_soportado=primero_malo, operador=op_malo, limite=limite, invalidos=len(invalidos))


# --------------------------------------------------------------------------------------
# Regresión, simulación completa y validación con MobileNetV2 del paper
# --------------------------------------------------------------------------------------
def modelos_manifiesto(manifiesto, raiz):
    res = []
    for r in csv.DictReader(open(manifiesto, encoding="utf-8")):
        if r["formato"] == "tflite" and r["disponibilidad_local"] == "archivo real":
            res.append((r["nombre"], Path(raiz) / r["ruta"]))
    return res


def escribir(ruta, filas, campos=None):
    """CSV en UTF-8. Si la ruta termina en .gz se comprime con mtime = 0, para que el archivo sea determinista."""
    campos = campos or list(dict.fromkeys(k for f in filas for k in f))
    if str(ruta).endswith(".gz"):
        with open(ruta, "wb") as crudo, gzip.GzipFile(fileobj=crudo, mode="wb", mtime=0, filename="") as gz,                 io.TextIOWrapper(gz, encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=campos)
            w.writeheader()
            w.writerows(filas)
        return
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


def regresion(args):
    ref = {r["modelo"]: r for r in csv.DictReader(open(args.comparacion, encoding="utf-8"))}
    ok = total = 0
    filas = []
    for nombre, ruta in modelos_manifiesto(args.manifiesto, args.raiz):
        g = Grafo(ruta)
        r = ref[nombre]
        for pol, col in (("ninguna", "pico_logico_B"), ("convencion_tinyengine", "pico_convencion_tinyengine_B")):
            mio, paso = g.pico_sin_parches(pol)
            # Segunda comprobación: la función original de analizar_tflite sobre el mismo grafo.
            orig, _, _ = at.pico_politica(g.io_pasos, g.productor, g.consumidores, g.tam, g.formas, g.salidas,
                                          g.entradas, g.N, g.pads_te if pol != "ninguna" else set(),
                                          pol != "ninguna", g.multiplicador, omitir_conversiones=pol != "ninguna")
            igual = mio == int(r[col]) == orig
            total += 1
            ok += igual
            filas.append(dict(modelo=nombre, politica=pol, pico_simulado_B=mio, pico_comparacion_csv_B=r[col],
                              pico_pico_politica_B=orig, coincide=igual))
            if not igual:
                print("DIFERENCIA", nombre, pol, mio, r[col], orig)
    escribir(Path(args.salida) / "regresion-sin-parches.csv", filas)
    print(f"regresión: {ok}/{total} coincidencias exactas")
    return ok == total


def simular(args):
    destino = Path(args.salida)
    destino.mkdir(parents=True, exist_ok=True)
    todas, resumen = [], []
    for nombre, ruta in modelos_manifiesto(args.manifiesto, args.raiz):
        g = Grafo(ruta)
        filas, info = simular_modelo(nombre, g)
        todas += filas
        resumen.append(dict(modelo=nombre, operadores=g.N, **info))
        print(nombre, g.N, info, len(filas), flush=True)
    campos = ["modelo", "n_patches", "split", "operador_split", "forma_salida_etapa", "n_tensores_cruce",
              "bytes_cruce_B", "entrada_cruza", "politica", "entrada", "pico_B", "pico_etapa_B", "pico_resto_B",
              "paso_pico_etapa", "pico_capa_a_capa_B", "reduccion_pct", "mac_etapa_completa", "mac_etapa_parches",
              "mac_etapa_parches_uniforme", "sobrecarga_mac_etapa", "sobrecarga_mac_total",
              "sobrecarga_mac_etapa_uniforme", "sobrecarga_mac_total_uniforme"]
    escribir(destino / "simulacion.csv.gz", todas, campos)   # 7,4 MB sin comprimir
    escribir(destino / "limites-por-modelo.csv", resumen)
    # Mejor split por modelo, n, política y modo de entrada: pico mínimo, luego menor sobrecarga y menor split.
    mejores = {}
    for f in todas:
        k = (f["modelo"], f["n_patches"], f["politica"], f["entrada"])
        clave = (f["pico_B"], f["sobrecarga_mac_total"], f["split"])
        if k not in mejores or clave < mejores[k][0]:
            mejores[k] = (clave, f)
    salida = []
    for k in sorted(mejores):
        f = mejores[k][1]
        salida.append({c: f[c] for c in ("modelo", "n_patches", "politica", "entrada", "split", "operador_split",
                                         "forma_salida_etapa", "pico_B", "pico_etapa_B", "pico_resto_B",
                                         "pico_capa_a_capa_B", "reduccion_pct", "sobrecarga_mac_etapa",
                                         "sobrecarga_mac_total", "sobrecarga_mac_total_uniforme")})
    escribir(destino / "mejor-por-modelo.csv", salida)
    print("filas simulación:", len(todas), "mejores:", len(salida))


# Variantes acumulativas para el contraste: cada paso añade una convención de TinyEngine citada.
VARIANTES_TE = (
    ("v0_convencion", "convencion_tinyengine", SIN_EMULACION),
    ("v1_sin_temporal", "emulacion_tinyengine", SIN_EMULACION),
    ("v2_uniforme", "emulacion_tinyengine", dict(SIN_EMULACION, uniforme=True)),
    ("v3_renombrado", "emulacion_tinyengine", dict(SIN_EMULACION, uniforme=True, renombrado=True)),
    ("v4_cruce_parche", "emulacion_tinyengine", dict(SIN_EMULACION, uniforme=True, renombrado=True, cruce_parche=True)),
    ("v5_add_completo", "emulacion_tinyengine", dict(uniforme=True, renombrado=True, cruce_parche=True,
                                                     add_completo=True, alinear=False)),
    ("v6_alineacion", "emulacion_tinyengine", dict(uniforme=True, renombrado=True, cruce_parche=True,
                                                   add_completo=True, alinear=True)),
)
ULTIMA = VARIANTES_TE[-1][0]
RESIZE_TE = {"CONV_2D", "DEPTHWISE_CONV_2D", "ADD"}


def rasgos_corte(g, s):
    """Rasgos estructurales del corte que la emulación no modela (para clasificar discrepancias)."""
    main = g.io_pasos[s - 1][2][0]
    cruce = g.cruzan(s)
    posteriores = [c for c in g.consumidores[main] if c > s]
    no_redim = sorted({g.io_pasos[p - 1][0] for p in range(1, s + 1)
                       if g.io_pasos[p - 1][0] not in RESIZE_TE | OMITIDOS
                       and not (g.io_pasos[p - 1][0] in ("PAD", "PADV2") and p in g.pads_te)})
    return dict(cruce_multiple=len(cruce) > 1, consumidores_posteriores=len(posteriores),
                ops_no_redimensionadas="|".join(no_redim),
                salida_no_cuadrada=g.formas[main][1] != g.formas[main][2], activaciones_fp32=g.es4B[main],
                corte_limpio=len(cruce) == 1 and len(posteriores) == 1)


def contraste(args):
    """Contrasta la simulación con la planificación real de TinyEngine por (modelo, n, split).

    El split_index de TinyEngine cuenta capas de su lista `layer`; la capa split_index-1 produce el
    tensor TFLite `tflite_tensor_corte`, y el split de la simulación es el paso TFLite que lo produce.
    Para cada fila se evalúan la política arquitectónica (memoria necesaria) y las variantes
    acumulativas VARIANTES_TE, y se comparan con `pico_vivos_B` (bytes vivos según los rectángulos de
    TinyEngine) y con `arena_B` (pico del asignador FirstFit).
    """
    destino = Path(args.salida)
    te = list(csv.DictReader(open(args.tinyengine, encoding="utf-8")))
    rutas = dict(modelos_manifiesto(args.manifiesto, args.raiz))
    grafos, filas = {}, []
    for r in te:
        if r["error"]:
            continue
        m = r["modelo"]
        if m not in grafos:
            g0 = Grafo(rutas[m])
            pols = ("arquitectonica",) + tuple(dict.fromkeys(v[1] for v in VARIANTES_TE))
            grafos[m] = (g0, {p: g0.pico_sin_parches(p) for p in pols})
        g, base = grafos[m]
        sp = g.productor.get(int(r["tflite_tensor_corte"]))
        n = int(r["n_patches"])
        fila = dict(modelo=m, n_patches=n, split_index_tinyengine=int(r["split_index"]), split_tflite=sp,
                    operador_split=g.io_pasos[sp - 1][0] if sp else "", capa_corte_op=r["capa_corte_op"],
                    arena_tinyengine_B=int(r["arena_B"]), pico_vivos_tinyengine_B=int(r["pico_vivos_B"]),
                    pico_vivos_etapa_tinyengine_B=r.get("pico_vivos_etapa_B", ""),
                    pico_vivos_resto_tinyengine_B=r.get("pico_vivos_resto_B", ""),
                    sobrecoste_asignador_B=int(r["arena_B"]) - int(r["pico_vivos_B"]),
                    mac_tinyengine_con_parches=int(r["mac_con_parches"]), mac_tinyengine_completo=int(r["mac_completo"]))
        if not sp or not g.corte_valido(sp, n):
            fila.update(motivo="corte no válido en la simulación")
            filas.append(fila)
            continue
        fila.update(motivo="", **rasgos_corte(g, sp))
        arq = evaluar_etapa(g, sp, n, base, ("arquitectonica",), entradas=("por_parche",))[0]
        fila.update(arquitectonica_B=arq["pico_B"], arquitectonica_etapa_B=arq["pico_etapa_B"],
                    arquitectonica_resto_B=arq["pico_resto_B"], n_tensores_cruce=arq["n_tensores_cruce"],
                    mac_sim_completo=g.mac_total,
                    mac_sim_exacto=round(g.mac_total - arq["mac_etapa_completa"] + arq["mac_etapa_parches"]),
                    mac_sim_uniforme=round(g.mac_total - arq["mac_etapa_completa"] + arq["mac_etapa_parches_uniforme"]))
        primera = ""
        for nombre, pol, emul in VARIANTES_TE:
            f = evaluar_etapa(g, sp, n, base, (pol,), emul=emul, entradas=("por_parche",), con_mac=False,
                              primera_capa_te=int(r["split_index"]) == 1)[0]
            fila[f"{nombre}_B"] = f["pico_B"]
            fila[f"{nombre}_etapa_B"] = f["pico_etapa_B"]
            fila[f"{nombre}_resto_B"] = f["pico_resto_B"]
            if not primera and f["pico_B"] == int(r["pico_vivos_B"]):
                primera = nombre
        fila["primera_variante_igual_a_vivos"] = primera
        fila["emulacion_igual_arena"] = fila[f"{ULTIMA}_B"] == int(r["arena_B"])
        fila["v0_igual_arena"] = fila["v0_convencion_B"] == int(r["arena_B"])
        fila["emulacion_menos_vivos_B"] = fila[f"{ULTIMA}_B"] - int(r["pico_vivos_B"])
        # Separación: memoria arquitectónica necesaria frente a lo que reserva TinyEngine. Las
        # contribuciones son marginales en el orden de VARIANTES_TE (diferencias de picos, no aditivas
        # en general); el residuo no emulado y el asignador cierran la suma hasta arena_B.
        fila["sobrecoste_tinyengine_B"] = int(r["arena_B"]) - arq["pico_B"]
        previo = arq["pico_B"]
        for nombre, _, _ in VARIANTES_TE[1:]:
            fila[f"aporte_{nombre}_B"] = fila[f"{nombre}_B"] - previo
            previo = fila[f"{nombre}_B"]
        fila["aporte_no_emulado_B"] = int(r["pico_vivos_B"]) - previo
        fila["aporte_asignador_B"] = int(r["arena_B"]) - int(r["pico_vivos_B"])
        fila["mac_sim_uniforme_igual_tinyengine"] = fila["mac_sim_uniforme"] == int(r["mac_con_parches"])
        fila["causa"] = causa_discrepancia(fila)
        filas.append(fila)
    escribir(destino / "contraste-tinyengine.csv", filas)
    comp = [f for f in filas if not f["motivo"]]
    print(f"TinyEngine sin error: {len(filas)}; comparables: {len(comp)}")
    print("v0 (convención, reparto exacto) == arena:", sum(f["v0_igual_arena"] for f in comp))
    print("emulación completa == arena:", sum(f["emulacion_igual_arena"] for f in comp))
    for nombre, _, _ in VARIANTES_TE:
        print(f"{nombre} == vivos:", sum(f[f"{nombre}_B"] == f["pico_vivos_tinyengine_B"] for f in comp))
    print("MAC uniformes de la simulación == MAC de TinyEngine:", sum(f["mac_sim_uniforme_igual_tinyengine"] for f in comp))
    resumen = []
    for causa, k in sorted(Counter(f["causa"] for f in comp).items(), key=lambda x: -x[1]):
        sub = [f for f in comp if f["causa"] == causa]
        resumen.append(dict(causa=causa, filas=k, modelos=len({f["modelo"] for f in sub}),
                            arena_igual_vivos=sum(f["aporte_asignador_B"] == 0 for f in sub),
                            arena_mayor_vivos=sum(f["aporte_asignador_B"] > 0 for f in sub),
                            arena_menor_vivos=sum(f["aporte_asignador_B"] < 0 for f in sub)))
        print(causa, k)
    escribir(destino / "clasificacion-discrepancias.csv", resumen)
    # Separación por modelo y n en cortes limpios (un solo tensor de cruce con un solo lector posterior),
    # donde el plan de TinyEngine conserva completos todos los tensores que lo necesitan.
    sep = []
    for (m, n) in sorted({(f["modelo"], f["n_patches"]) for f in comp}):
        sub = [f for f in comp if f["modelo"] == m and f["n_patches"] == n and f["corte_limpio"]]
        if not sub:
            continue
        a = min(sub, key=lambda f: (f["arquitectonica_B"], f["split_tflite"]))
        t = min(sub, key=lambda f: (f["arena_tinyengine_B"], f["split_tflite"]))
        g, base = grafos[m]
        sep.append(dict(modelo=m, n_patches=n, cortes_limpios=len(sub),
                        capa_a_capa_arquitectonica_B=base["arquitectonica"][0],
                        capa_a_capa_convencion_tinyengine_B=base["convencion_tinyengine"][0],
                        min_arquitectonica_B=a["arquitectonica_B"], split_arquitectonica=a["split_tflite"],
                        sobrecarga_mac_halo_exacto=round(a["mac_sim_exacto"] / a["mac_sim_completo"] - 1, 4),
                        sobrecarga_mac_uniforme=round(a["mac_sim_uniforme"] / a["mac_sim_completo"] - 1, 4),
                        arena_tinyengine_mismo_split_B=a["arena_tinyengine_B"],
                        min_arena_tinyengine_B=t["arena_tinyengine_B"], split_tinyengine=t["split_tflite"],
                        pico_vivos_tinyengine_B=t["pico_vivos_tinyengine_B"],
                        arquitectonica_en_split_tinyengine_B=t["arquitectonica_B"],
                        sobrecarga_mac_tinyengine=round(t["mac_tinyengine_con_parches"] / t["mac_tinyengine_completo"] - 1, 4)))
    escribir(destino / "separacion-por-modelo.csv", sep)


CAUSAS = {
    "v0_convencion": "coincide sin emulación (convención de alias de TinyEngine, reparto exacto)",
    "v1_sin_temporal": "temporal de la depthwise fuera de la arena (TinyEngine: búfer im2col)",
    "v2_uniforme": "parche uniforme D//n sin recorte del halo (TinyEngine)",
    "v3_renombrado": "búfer completo vivo hasta el final y parche de salida con búfer propio (TinyEngine)",
    "v4_cruce_parche": "tensor de cruce no principal con tamaño de parche (TinyEngine)",
    "v5_add_completo": "salida de ADD de la etapa sin redimensionar (TinyEngine)",
    "v6_alineacion": "alineación a 4 B (TinyEngine)",
}


def causa_discrepancia(f):
    """Causa de la fila: primera convención acumulada que reproduce los bytes vivos de TinyEngine, o rasgo no emulado."""
    if f["primera_variante_igual_a_vivos"]:
        return CAUSAS[f["primera_variante_igual_a_vivos"]]
    rasgos = []
    if f["ops_no_redimensionadas"]:
        rasgos.append(f"operador no redimensionado por patchResize en la etapa ({f['ops_no_redimensionadas']})")
    if f["salida_no_cuadrada"]:
        rasgos.append("salida de la etapa no cuadrada (grain_rf usa max(H, W))")
    if f["activaciones_fp32"]:
        rasgos.append("activaciones FP32 (la depthwise in situ de TinyEngine exige int8)")
    return "sin explicar: " + ("; ".join(rasgos) if rasgos else "sin rasgo identificado")


def construir_mbv2(ruta_tflite):
    """MobileNetV2 1.0, 224x224, INT8 completo con datos representativos aleatorios (solo estructura)."""
    import tensorflow as tf
    tf.keras.utils.set_random_seed(0)
    m = tf.keras.applications.MobileNetV2(weights=None, alpha=1.0, input_shape=(224, 224, 3))
    rng = np.random.default_rng(0)

    def datos():
        for _ in range(8):
            yield [rng.random((1, 224, 224, 3), dtype=np.float32)]
    conv = tf.lite.TFLiteConverter.from_keras_model(m)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    conv.representative_dataset = datos
    conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    conv.inference_input_type = tf.int8
    conv.inference_output_type = tf.int8
    Path(ruta_tflite).write_bytes(conv.convert())


def mbv2_paper(args):
    """Validación con MobileNetV2 1.0 a 224x224 frente a MCUNetV2 (Figura 1 y Tabla 1: 1372 kB y 172 kB con 4x4)."""
    destino = Path(args.salida)
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(args.modelo) if args.modelo else Path(tmp) / "mbv2_224_int8.tflite"
        if not ruta.exists():
            construir_mbv2(ruta)
        g = Grafo(ruta)
    pols = ("convencion_tinyengine", "convencion_tinyengine_pad_espacial", "arquitectonica", "analitica_mcunetv2")
    base = {pol: g.pico_sin_parches(pol) for pol in pols}
    print("operadores:", g.N, "entrada:", g.formas[g.entradas[0]], "primer no soportado:", g.primer_no_soportado(),
          "MAC totales:", g.mac_total)
    limite = g.primer_no_soportado()[0] - 1
    filas = []
    for s in range(1, limite + 1):
        if not g.corte_valido(s, 4):
            continue
        for emul_nombre, emul in (("exacto", SIN_EMULACION), ("uniforme", dict(SIN_EMULACION, uniforme=True))):
            for f in evaluar_etapa(g, s, 4, base, pols, emul=emul, entradas=("por_parche",)):
                filas.append(dict(n_patches=4, reparto=emul_nombre, **f))
    escribir(destino / "validacion-mobilenetv2.csv", filas)
    print("capa a capa (B):", {k: v for k, v in base.items()})
    # Corte del paper: tras el stem y los bloques 1..4 del paper (paso TFLite 15, salida 28x28x32).
    for f in filas:
        if f["split"] == 15:
            print("corte 15", f["reparto"], f["politica"], "pico", f["pico_B"], "=", round(f["pico_B"] / 1024, 2),
                  "kB; etapa", f["pico_etapa_B"], "resto", f["pico_resto_B"], "MAC etapa", f["mac_etapa_parches"],
                  "uniforme", f["mac_etapa_parches_uniforme"], "de", f["mac_etapa_completa"])
    for pol in pols:
        for rep in ("exacto", "uniforme"):
            mej = min((f for f in filas if f["politica"] == pol and f["reparto"] == rep),
                      key=lambda f: (f["pico_B"], f["split"]))
            print("mejor", rep, pol, mej["split"], mej["operador_split"], mej["forma_salida_etapa"], mej["pico_B"],
                  round(mej["pico_B"] / 1024, 2), "kB")


def principal():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nombre in ("regresion", "simular", "contraste", "mbv2-paper"):
        p = sub.add_parser(nombre)
        p.add_argument("--salida", required=True)
        if nombre != "mbv2-paper":
            p.add_argument("--raiz", required=True)
            p.add_argument("--manifiesto", required=True)
        else:
            p.add_argument("--modelo", default="", help="TFLite de MbV2 ya convertido (se crea si no existe)")
        if nombre == "regresion":
            p.add_argument("--comparacion", required=True)
        if nombre == "contraste":
            p.add_argument("--tinyengine", required=True)
    a = ap.parse_args()
    if a.cmd == "regresion":
        sys.exit(0 if regresion(a) else 1)
    elif a.cmd == "simular":
        simular(a)
    elif a.cmd == "contraste":
        contraste(a)
    else:
        mbv2_paper(a)


if __name__ == "__main__":
    principal()
