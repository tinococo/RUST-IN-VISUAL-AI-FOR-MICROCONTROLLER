"""Cola persistente y memoria temporal del arena de TFLM con ESP-NN en ESP32-S3, estimadas en el host.

Uso (en .tflite-venv):
    python -I scripts/vision/arena_tflm_persistente.py --flatbuffers <flatbuffers v25.9.23>/include
           --compilacion <directorio temporal> [--salida results/runtime/arena-tflm-persistente]
    python -I scripts/vision/arena_tflm_persistente.py --reutilizar-tamanos
           results/runtime/arena-tflm-persistente/procedencia.json      # sin toolchain

Completa la etapa E (arena_tflm_esp_nn.py), que solo calcula la sección no
persistente (head: activaciones y scratch). Aquí se reproduce, con aritmética de
punteros, lo que TFLM c30ea54c y el glue de esp-tflite-micro 131773e6 colocan en el
arena desde MicroInterpreter() hasta el final de AllocateTensors():

1. Tamaños de estructuras: se compilan con xtensa-esp32s3-elf-g++ en
   arena_tflm_persistente_sizeof.cc y se leen del .rodata del objeto (nm + objdump).
2. Cola persistente (crece desde el final del arena hacia abajo,
   single_arena_buffer_allocator.cc:107-122: tail = AlignPointerDown(tail - n, a)):
   - MicroAllocator::Create (micro_allocator.cc:552-579, 84-102 y
     single_arena_buffer_allocator.cc:43-52): SingleArenaBufferAllocator,
     GreedyMemoryPlanner y MicroAllocator.
   - StartModelAllocation (:624-666): MicroBuiltinDataAllocator, SubgraphAllocations,
     TfLiteEvalTensor × tensores (:1036-1068) y NodeAndRegistration × operadores (:770-793).
   - PrepareNodeAndRegistrationDataFromFlatbuffer (micro_interpreter.cc:107-198): los
     TfLite*Params de cada operador (flatbuffer_conversions.cc, Allocate<T>()).
   - InitSubgraphs (micro_interpreter_graph.cc:101-137): datos de operador del Init.
     Pasan por MicroAllocator::AllocatePersistentBuffer, alineados a 16 (:689-692).
   - PrepareSubgraphs: multiplicadores y desplazamientos por canal (conv.cc:100-106,
     depthwise_conv.cc:218-223, fully_connected_common.cc:111-116), también a 16.
   - Operadores SHAPE, STRIDED_SLICE y PACK: ver el comentario bajo INIT (kernels/shape.cc,
     strided_slice_common.cc y pack.cc de tflite-micro; el glue no los sustituye).
   - FinishModelAllocation: ScratchBufferHandle × peticiones (:1213-1230).
   - AllocateTensors: punteros y TfLiteTensor persistentes de entradas y salidas, con su
     TfLiteAffineQuantization y zero_point (micro_interpreter.cc:232-276 y
     micro_allocator.cc:795-835, 286-330).
3. Memoria temporal desde el inicio del arena (head/temp):
   - Peticiones de scratch: búfer redimensionable de ScratchBufferRequest con
     (peticiones + kMaxScratchBuffersPerOp = 12) entradas (:53, 735-763, 1232-1248).
   - Prepare del nodo i: TfLiteTensor temporales (y su cuantización) que piden el glue
     y las funciones comunes. DeallocateTemp no mueve el puntero temp_
     (single_arena_buffer_allocator.cc:141-144); solo ResetTempAllocations, al cerrar
     el nodo (micro_allocator.cc:736), lo devuelve al head.
   - CommitStaticMemoryPlan (:1116-1211): subgraph_offsets y AllocationInfo ×
     (tensores + peticiones) (micro_allocation_info.cc:104-145), y después todo lo que
     queda como arena del GreedyMemoryPlanner, que necesita per_buffer_size() por búfer
     (greedy_memory_planner.cc:63-87 y .h:101-109).
   - Al terminar: head = plan máximo (arena_greedy_64K_B de la etapa E).

Requisito de cada fase (arena alineado a 16 en base y tamaño; asignación en el orden
real del código):
- prepare_i = fin de temporales del nodo i + cola persistente tras su Prepare. Es exacto
  si la última reserva temporal del nodo es posterior a la última persistente (conv y
  depthwise) y una cota superior en otro caso.
- planificación = AlignUp(fin de AllocationInfo, 16) + per_buffer_size × búferes +
  AlignUp(cola antes de las E/S, 16).
- final = head de la etapa E + cola persistente final.
arena mínima estimada = AlignUp(máximo de los tres, 16).

Límites: es una simulación del código fuente; no se ha medido en el ESP32-S3
(no hay RecordingMicroAllocator ni arena_used_bytes() del dispositivo). No incluye la
RAM fuera del arena (objeto MicroInterpreter, resolver, pilas, cachés de ESP-NN) ni la
compresión de TFLM (USE_TFLM_COMPRESSION no se define en esp-tflite-micro).
"""
import argparse
import csv
import datetime
import hashlib
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from analizar_tflite import BYTES_TIPO, NOMBRES_TIPO, codigo_op, sha256   # noqa: E402
from arena_tflm_esp_nn import (LAB, MODELOS, RAIZ, UP, analizar_opciones_tflite, anonimizar, escribir,   # noqa: E402
                               git_head, rutas_modelos)

TOOLCHAIN = Path.home() / ".rustup/toolchains/esp/xtensa-esp-elf/bin"
SONDA = AQUI / "arena_tflm_persistente_sizeof.cc"
MAX_SCRATCH_POR_OP = 12          # micro_allocator.cc:53 (kMaxScratchBuffersPerOp)
VERSION_FLATBUFFERS = (25, 9, 23)  # schema_generated.h:11-14 de tflite-micro c30ea54c
BANDERAS = ["-std=gnu++17", "-O2", "-DTF_LITE_STATIC_MEMORY", "-DTF_LITE_DISABLE_X86_NEON", "-DESP_NN",
            "-DFLATBUFFERS_LOCALE_INDEPENDENT=0", "-DFLATBUFFERS_PREFER_PRINTF=1"]   # CMakeLists.txt:123-129
FUENTES = {r: [f"tensorflow/lite/micro/{f}" for f in (
    "micro_allocator.cc", "micro_allocator.h", "micro_allocation_info.cc", "micro_allocation_info.h",
    "micro_interpreter.cc", "micro_interpreter_graph.cc", "micro_context.cc", "micro_interpreter_context.cc",
    "micro_common.h", "micro_common.cc", "arena_allocator/single_arena_buffer_allocator.cc",
    "memory_planner/greedy_memory_planner.cc", "memory_planner/greedy_memory_planner.h",
    "flatbuffer_conversions.cc", "kernels/conv_common.cc", "kernels/depthwise_conv_common.cc",
    "kernels/fully_connected_common.cc", "kernels/add_common.cc", "kernels/mul_common.cc",
    "kernels/pad_common.cc", "kernels/pooling_common.cc", "kernels/reduce_common.cc",
    "kernels/softmax_common.cc", "kernels/quantize_common.cc", "kernels/transpose.h",
    "kernels/reshape_common.cc", "kernels/resize_nearest_neighbor.cc", "kernels/dequantize.cc",
    "kernels/dequantize_common.cc", "kernels/shape.cc", "kernels/strided_slice.cc",
    "kernels/strided_slice_common.cc", "kernels/strided_slice.h", "kernels/pack.cc", "kernels/transpose.cc",
    "kernels/transpose_common.cc", "kernels/internal/types.h")] for r in ("tflite-micro", "esp-tflite-micro")}
GLUE = [f"tensorflow/lite/micro/kernels/esp_nn/{k}.cc" for k in (
    "conv", "depthwise_conv", "fully_connected", "add", "mul", "pad", "pooling", "reduce", "softmax",
    "quantize", "transpose")]

# Datos de builtin (flatbuffer_conversions.cc: Parse* con Allocate<T>()); PAD, QUANTIZE,
# DEQUANTIZE y TRANSPOSE no reservan nada.
BUILTIN = {"CONV_2D": "TfLiteConvParams", "DEPTHWISE_CONV_2D": "TfLiteDepthwiseConvParams",
           "AVERAGE_POOL_2D": "TfLitePoolParams", "MAX_POOL_2D": "TfLitePoolParams", "ADD": "TfLiteAddParams",
           "MUL": "TfLiteMulParams", "RESHAPE": "TfLiteReshapeParams",
           "RESIZE_NEAREST_NEIGHBOR": "TfLiteResizeNearestNeighborParams", "SOFTMAX": "TfLiteSoftmaxParams",
           "MEAN": "TfLiteReducerParams", "FULLY_CONNECTED": "TfLiteFullyConnectedParams",
           "SHAPE": "TfLiteShapeParams",                # flatbuffer_conversions.cc:1703-1727 (ParseShape)
           "STRIDED_SLICE": "TfLiteStridedSliceParams",  # flatbuffer_conversions.cc:1943-1975 (ParseStridedSlice)
           "PACK": "TfLitePackParams"}                  # flatbuffer_conversions.cc:1063-1089 (ParsePack)
# user_data que reserva el Init (todas con context->AllocatePersistentBuffer, alineación 16).
INIT = {"CONV_2D": "EspConvNodeData",                 # esp_nn/conv.cc:47-50
        "DEPTHWISE_CONV_2D": "EspConvNodeData",       # esp_nn/depthwise_conv.cc:46-50
        "FULLY_CONNECTED": "OpDataFullyConnected",    # esp_nn/fully_connected.cc:39-44
        "AVERAGE_POOL_2D": "OpDataPooling", "MAX_POOL_2D": "OpDataPooling",   # esp_nn/pooling.cc:228-231
        "ADD": "OpDataAdd",                           # esp_nn/add.cc:196-199
        "MUL": "OpDataMul",                           # mul_common.cc:32-34
        "PAD": "PadOpData",                           # pad_common.cc:24-26
        "MEAN": "OpDataReduce",                       # esp_nn/reduce.cc:41-45
        "SOFTMAX": "EspSoftmaxNodeData",              # esp_nn/softmax.cc:50-53
        "QUANTIZE": "EspQuantizeLutData",             # esp_nn/quantize.cc:44-52 (ESP_NN)
        "DEQUANTIZE": "DequantizeOpData",             # dequantize.cc:30-33
        "STRIDED_SLICE": "StridedSliceOpData"}        # strided_slice_common.cc:128-131 (StridedSliceInit)
# RESHAPE, RESIZE_NEAREST_NEIGHBOR (resize_nearest_neighbor.cc:118-121), TRANSPOSE (esp_nn/transpose.cc:146-148),
# SHAPE (shape.cc:62-64) y PACK (pack.cc:112-114) registran init = nullptr. TRANSPOSE y PACK no reservan builtin_data
# (ParseTranspose, flatbuffer_conversions.cc:2045-2047, devuelve kTfLiteOk sin Allocate; TRANSPOSE_CONV es otro operador).
# PACK registra prepare = nullptr (pack.cc:112-114): sin TfLiteTensor temporales (micro_interpreter_graph.cc:155).
# SHAPE: ShapePrepare (shape.cc:37-42) solo comprueba NumInputs/NumOutputs, sin tensores temporales.
# STRIDED_SLICE: StridedSliceContext (strided_slice_common.cc:31-51) pide en el constructor 5 temporales
# (entrada, begin, end, strides, salida) y StridedSlicePrepare (:133-153) no reserva nada más (memcpy sobre user_data).
# El glue de esp-tflite-micro no sustituye SHAPE, PACK, STRIDED_SLICE ni RESIZE_NEAREST_NEIGHBOR (no existen en kernels/esp_nn/).
# esp_nn/transpose.cc sí sustituye TRANSPOSE, pero conserva init = nullptr y TransposePrepare (esp_nn/transpose.cc:146-148).


def alinear_a(n, a):
    return -(-int(n) // a) * a


# ------------------------------------------------------------ compilación ----
def compilar_sonda(compilacion, flatbuffers):
    base = Path(flatbuffers) / "flatbuffers" / "base.h"
    texto = base.read_text(encoding="utf-8")
    version = tuple(int(re.search(rf"#define FLATBUFFERS_VERSION_{k} (\d+)", texto).group(1))
                    for k in ("MAJOR", "MINOR", "REVISION"))
    if version != VERSION_FLATBUFFERS:
        raise SystemExit(f"flatbuffers {version} no coincide con {VERSION_FLATBUFFERS}")
    compilacion.mkdir(parents=True, exist_ok=True)
    gxx, nm, objdump = (str(TOOLCHAIN / f"xtensa-esp32s3-elf-{h}") for h in ("g++", "nm", "objdump"))
    objeto = compilacion / "arena_tflm_persistente_sizeof.o"
    cmd = [gxx, *BANDERAS, "-I", str(UP / "tflite-micro"), "-I", str(flatbuffers), "-c", str(SONDA),
           "-o", str(objeto)]
    subprocess.run(cmd, check=True)
    version_gcc = subprocess.run([gxx, "--version"], capture_output=True, text=True,
                                 check=True).stdout.splitlines()[0]
    simbolos = {}
    for linea in subprocess.run([nm, "-S", "--defined-only", str(objeto)], capture_output=True, text=True,
                                check=True).stdout.splitlines():
        partes = linea.split()
        if len(partes) == 4 and partes[3].startswith("nyp_"):
            simbolos[partes[3]] = (int(partes[0], 16), int(partes[1], 16))
    rodata = bytearray()
    for linea in subprocess.run([objdump, "-s", "-j", ".rodata", str(objeto)], capture_output=True, text=True,
                                check=True).stdout.splitlines():
        m = re.match(r"^ ([0-9a-f]{4,}) ((?:[0-9a-f]{2,8} ){1,4})", linea + " ")
        if m:
            direccion = int(m.group(1), 16)
            datos = bytes.fromhex("".join(m.group(2).split()))
            rodata[direccion:direccion + len(datos)] = datos
    tamanos = {}
    for nombre, (direccion, tam) in sorted(simbolos.items()):
        if tam != 4:
            raise SystemExit(f"{nombre}: tamaño de símbolo {tam}")
        tamanos[nombre[4:]] = int.from_bytes(rodata[direccion:direccion + 4], "little")
    comandos = dict(compilar=" ".join(cmd), nm=f"{nm} -S --defined-only {objeto}",
                    objdump=f"{objdump} -s -j .rodata {objeto}")
    return tamanos, version_gcc, comandos, version


# ---------------------------------------------------------------- modelo ----
class Cola:
    """Cola persistente: used crece como tail = AlignPointerDown(tail - n, a) con el final alineado a 16."""

    def __init__(self):
        self.usado, self.asientos = 0, []

    def reservar(self, fase, concepto, n, a, detalle=""):
        antes = self.usado
        self.usado = alinear_a(self.usado + n, a)
        self.asientos.append(dict(fase=fase, concepto=concepto, pedido=n, alineacion=a,
                                  consumido=self.usado - antes, detalle=detalle))


def leer_csv(ruta):
    return list(csv.DictReader(open(ruta, encoding="utf-8")))


def analizar(nombre, ruta, T, fila_head, scratch_capas):
    from tensorflow.lite.tools import flatbuffer_utils
    modelo = flatbuffer_utils.read_model(str(ruta))
    if len(modelo.subgraphs) != 1:
        raise ValueError(f"{nombre}: {len(modelo.subgraphs)} subgrafos")
    sg = modelo.subgraphs[0]
    nt, nops = len(sg.tensors), len(sg.operators)
    tipo = [NOMBRES_TIPO.get(t.type, "?") for t in sg.tensors]
    forma = [[int(x) for x in (t.shape if t.shape is not None else [])] for t in sg.tensors]

    def constante(t):
        b = modelo.buffers[t.buffer] if t.buffer < len(modelo.buffers) else None
        return b is not None and b.data is not None and len(b.data) > 0

    def canales_cuant(i):
        # micro_allocator.cc:286-290: hay cuantización afín si scale y zero_point no están vacíos.
        q = sg.tensors[i].quantization
        if q is None or q.scale is None or q.zeroPoint is None or len(q.scale) == 0 or len(q.zeroPoint) == 0:
            return 0
        return len(q.scale)

    if any(t.isVariable for t in sg.tensors):
        raise ValueError(f"{nombre}: tensores variables no modelados")
    planificados = sum(1 for i, t in enumerate(sg.tensors)
                       if not constante(t) and int(np.prod(forma[i] or [1])) * BYTES_TIPO[tipo[i]] != 0)

    def S(k):
        return T[f"sizeof_{k}"]

    def A(k):
        return T[f"alignof_{k}"]

    alin = T["valor_MicroArenaBufferAlignment"]
    cola = Cola()
    # MicroAllocator::Create(tensor_arena, size, kGreedy): micro_allocator.cc:552-563.
    for k in ("SingleArenaBufferAllocator", "GreedyMemoryPlanner", "MicroAllocator"):
        cola.reservar("Create", k, S(k), A(k))
    # StartModelAllocation: micro_allocator.cc:636-664.
    cola.reservar("StartModelAllocation", "MicroBuiltinDataAllocator", S("MicroBuiltinDataAllocator"),
                  A("MicroBuiltinDataAllocator"))
    cola.reservar("StartModelAllocation", "SubgraphAllocations", S("SubgraphAllocations"), A("SubgraphAllocations"))
    cola.reservar("StartModelAllocation", "TfLiteEvalTensor", S("TfLiteEvalTensor") * nt, A("TfLiteEvalTensor"),
                  f"{nt} tensores")
    cola.reservar("StartModelAllocation", "NodeAndRegistration", S("NodeAndRegistration") * nops,
                  A("NodeAndRegistration"), f"{nops} operadores")

    ops = []
    for op in sg.operators:
        nop = codigo_op(modelo, op)
        if nop not in BUILTIN and nop not in INIT and nop not in ("PAD", "QUANTIZE", "DEQUANTIZE", "TRANSPOSE",
                                                                  "RESHAPE", "RESIZE_NEAREST_NEIGHBOR", "SHAPE", "PACK"):
            raise ValueError(f"{nombre}: operador {nop} sin modelo de memoria")
        ent = [int(x) for x in (op.inputs if op.inputs is not None else [])]
        sal = [int(x) for x in (op.outputs if op.outputs is not None else [])]
        ops.append((nop, ent, sal))
    # PrepareNodeAndRegistrationDataFromFlatbuffer: datos de builtin, en orden de operador.
    for nop, _, _ in ops:
        if nop in BUILTIN:
            cola.reservar("Parse", "datos_builtin", S(BUILTIN[nop]), A(BUILTIN[nop]), nop)
    # InitSubgraphs: todos los Init antes de cualquier Prepare.
    for nop, _, _ in ops:
        if nop in INIT:
            cola.reservar("Init", "datos_operador", S(INIT[nop]), alin, nop)

    # Peticiones de scratch por nodo (glue de ESP-NN y reduce_common.cc), caché de 64 KB.
    sbr = S("ScratchBufferRequest")
    inicio_head = alinear_a(0, A("ScratchBufferRequest"))
    peticiones = 0
    filas_nodo, req_prepare, nodo_max = [], -1, None

    def opcional(lista, k):
        return lista[k] if k < len(lista) and lista[k] >= 0 else None

    for i, (nop, ent, sal) in enumerate(ops):
        # Prepare: TfLiteTensor temporales, en el orden de llamada.
        if nop in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            # glue (conv.cc:62-70 / depthwise_conv.cc:174-182) y CalculateOpData*
            # (conv_common.cc:97-106 / depthwise_conv_common.cc:99-108).
            temp = [sal[0], ent[0], ent[1], ent[0], ent[1], opcional(ent, 2), sal[0]]
        elif nop == "FULLY_CONNECTED":
            temp = [ent[0], ent[1], opcional(ent, 2), sal[0]]          # esp_nn/fully_connected.cc:56-65
        elif nop in ("ADD", "MUL"):
            temp = [ent[0], ent[1], sal[0]]                              # add_common.cc:85-92, mul_common.cc:40-47
        elif nop == "PAD":
            temp = [ent[0], ent[1], opcional(ent, 2) if len(ent) == 3 else None, sal[0]]   # pad_common.cc:37-48
        elif nop in ("AVERAGE_POOL_2D", "MAX_POOL_2D", "RESHAPE", "SOFTMAX", "DEQUANTIZE"):
            # pooling_common.cc:58-62, reshape_common.cc:34-38, esp_nn/softmax.cc:138-141,
            # dequantize_common.cc:37-39.
            temp = [ent[0], sal[0]]
        elif nop == "QUANTIZE":
            temp = [ent[0], sal[0], ent[0], sal[0]]                      # quantize_common.cc:40-42 y esp_nn/quantize.cc:64-65
        elif nop == "MEAN":
            temp = [ent[0], sal[0], ent[1]]                              # reduce_common.cc:237-242
        elif nop in ("RESIZE_NEAREST_NEIGHBOR", "TRANSPOSE"):
            temp = [ent[0], ent[1], sal[0]]                              # resize_nearest_neighbor.cc:40-45, transpose.h:29-35
        elif nop in ("SHAPE", "PACK"):
            temp = []                                                    # shape.cc:37-42 (sin temporales), pack.cc:112-114 (sin Prepare)
        elif nop == "STRIDED_SLICE":
            temp = [ent[0], ent[1], ent[2], ent[3], sal[0]]              # strided_slice_common.cc:35-43
        else:
            raise ValueError(nop)
        if nop == "SOFTMAX" and (tipo[ent[0]] == "INT16" or tipo[sal[0]] == "INT16"):
            raise ValueError(f"{nombre}: SOFTMAX int16 (tablas LUT persistentes) no modelado")
        head = inicio_head + sbr * (peticiones + MAX_SCRATCH_POR_OP)
        p = head
        n_temp, n_cuant = 0, 0
        for t in temp:
            if t is None:
                continue
            p = alinear_a(p, A("TfLiteTensor")) + S("TfLiteTensor")
            n_temp += 1
            c = canales_cuant(t)
            if c:
                n_cuant += 1
                p = alinear_a(p, A("TfLiteAffineQuantization")) + S("TfLiteAffineQuantization")
                p = alinear_a(p, A("TfLiteIntArray")) + S("TfLiteIntArray") + S("int") * c
        # Prepare: reservas persistentes por canal.
        if nop in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            if tipo[ent[0]] != "INT8":
                raise ValueError(f"{nombre}: {nop} con entrada {tipo[ent[0]]} no modelado")
            canales = forma[ent[1]][0 if nop == "CONV_2D" else 3]   # kConvQuantizedDimension / kDepthwiseConvQuantizedDimension
            for k in ("multiplicador", "desplazamiento"):
                cola.reservar("Prepare", "por_canal", 4 * canales, alin, f"{nop} paso {i + 1} {k}")
        if nop == "FULLY_CONNECTED" and tipo[ent[0]] != "FLOAT32" and canales_cuant(ent[1]) > 1:
            for k in ("multiplicador", "desplazamiento"):
                cola.reservar("Prepare", "por_canal", 4 * canales_cuant(ent[1]), alin, f"{nop} paso {i + 1} {k}")
        # Peticiones de scratch de este nodo.
        nuevas = 0
        if nop in ("CONV_2D", "DEPTHWISE_CONV_2D", "SOFTMAX"):
            nuevas = 1 if int(scratch_capas.get(i + 1, 0)) > 0 else 0
        elif nop == "MEAN":
            nuevas = (1 if tipo[ent[0]] in ("INT8", "INT16") else 0) + 2   # reduce_common.cc:250-264
        req = p + cola.usado
        filas_nodo.append(dict(modelo=nombre, paso=i + 1, operador=nop, tensores_temporales=n_temp,
                               con_cuantizacion=n_cuant, head_peticiones_B=head - inicio_head,
                               fin_temporales_B=p, cola_persistente_B=cola.usado, requisito_B=req,
                               peticiones_scratch_nuevas=nuevas))
        if req > req_prepare:
            req_prepare, nodo_max = req, (i + 1, nop, p)
        peticiones += nuevas

    if peticiones != int(fila_head["peticiones_scratch_64K"]):
        raise ValueError(f"{nombre}: {peticiones} peticiones frente a {fila_head['peticiones_scratch_64K']} de la etapa E")
    if planificados != int(fila_head["tensores_planificados"]):
        raise ValueError(f"{nombre}: {planificados} tensores planificados frente a {fila_head['tensores_planificados']}")
    # FinishModelAllocation.
    if peticiones:
        cola.reservar("FinishModelAllocation", "ScratchBufferHandle", S("ScratchBufferHandle") * peticiones,
                      A("ScratchBufferHandle"), f"{peticiones} peticiones")
    cola_previa_es = cola.usado
    head_commit = inicio_head + sbr * (peticiones + MAX_SCRATCH_POR_OP)
    p = alinear_a(head_commit, A("size_t")) + S("size_t")                      # micro_allocation_info.cc:106-109
    n_info = nt + peticiones
    p = alinear_a(p, A("AllocationInfo")) + S("AllocationInfo") * n_info       # :130-137
    fin_info = p
    buferes = planificados + peticiones
    inicio_planner = alinear_a(fin_info, alin)                                 # micro_allocator.cc:1160-1165
    tablas = T["valor_per_buffer_size"] * buferes
    temporal_plan = inicio_planner + tablas
    req_plan = temporal_plan + alinear_a(cola_previa_es, alin)
    # AllocateTensors: E/S persistentes.
    for fase, lista in (("entradas", sg.inputs), ("salidas", sg.outputs)):
        lista = [int(x) for x in (lista if lista is not None else [])]
        cola.reservar("AllocateTensors", "tensores_E/S", S("puntero") * len(lista), alin, f"punteros {fase}")
        for t in lista:
            cola.reservar("AllocateTensors", "tensores_E/S", S("TfLiteTensor"), A("TfLiteTensor"), f"{fase} t{t}")
            c = canales_cuant(t)
            if c:
                cola.reservar("AllocateTensors", "tensores_E/S", S("TfLiteAffineQuantization"),
                              A("TfLiteAffineQuantization"), f"{fase} t{t} cuantización")
                cola.reservar("AllocateTensors", "tensores_E/S", S("TfLiteIntArray") + S("int") * c,
                              A("TfLiteIntArray"), f"{fase} t{t} zero_point")
    head_e = int(fila_head["arena_greedy_64K_B"])
    req_final = head_e + cola.usado
    reqs = {"prepare": req_prepare, "planificacion": req_plan, "final": req_final}
    fase = max(reqs, key=reqs.get)
    arena = alinear_a(max(reqs.values()), alin)

    conceptos = {}
    for a in cola.asientos:
        c = conceptos.setdefault((a["fase"], a["concepto"]), dict(asignaciones=0, pedido=0, consumido=0))
        c["asignaciones"] += 1
        c["pedido"] += a["pedido"]
        c["consumido"] += a["consumido"]
    filas_c = [dict(modelo=nombre, fase=f, concepto=k, asignaciones=v["asignaciones"], bytes_pedidos=v["pedido"],
                    bytes_con_alineacion=v["consumido"]) for (f, k), v in conceptos.items()]
    por_concepto = {}
    for (f, k), v in conceptos.items():
        por_concepto[k] = por_concepto.get(k, 0) + v["consumido"]
    fila = dict(modelo=nombre, sha256=sha256(ruta), tensores=nt, operadores=nops, tensores_planificados=planificados,
                peticiones_scratch_64K=peticiones, buferes_planificador=buferes)
    fila.update({f"cola_{k.replace('/', '_')}_B": v for k, v in por_concepto.items()})
    fila.update(cola_persistente_antes_ES_B=cola_previa_es, cola_persistente_final_B=cola.usado,
                cola_relleno_alineacion_B=sum(a["consumido"] - a["pedido"] for a in cola.asientos),
                prepare_paso_max=nodo_max[0], prepare_operador_max=nodo_max[1], prepare_fin_temporales_B=nodo_max[2],
                requisito_prepare_B=req_prepare,
                plan_head_peticiones_B=head_commit - inicio_head, plan_allocation_info_B=fin_info - head_commit,
                plan_tablas_greedy_B=tablas, plan_temporal_total_B=temporal_plan, requisito_planificacion_B=req_plan,
                head_etapa_E_64K_B=head_e, requisito_final_B=req_final, fase_limitante=fase,
                arena_minima_estimada_B=arena, aumento_sobre_head_B=arena - head_e,
                fraccion_head=round(head_e / arena, 4), fraccion_persistente=round(cola.usado / arena, 4),
                fraccion_temporal_planificacion=round(temporal_plan / arena, 4))
    return fila, filas_c, filas_nodo


# ---------------------------------------------------------------- informe ----
def principal():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--salida", type=Path, default=RAIZ / "results/runtime/arena-tflm-persistente")
    p.add_argument("--compilacion", type=Path, help="directorio temporal para el objeto de la sonda")
    p.add_argument("--flatbuffers", type=Path, help="directorio include de flatbuffers v25.9.23")
    p.add_argument("--reutilizar-tamanos", type=Path, help="procedencia.json previo con los tamaños compilados")
    p.add_argument("--modelos", type=lambda s: [m for m in s.split(",") if m],
                   help="lista de modelos separada por comas que sustituye a MODELOS")
    p.add_argument("--tflite", action="append", metavar="NOMBRE=RUTA",
                   help="modelo fuera del manifiesto, nombre=ruta (repetible). Sin --modelos se analizan solo estos")
    p.add_argument("--etapa-e", type=Path, default=RAIZ / "results/runtime/arena-tflm-esp-nn",
                   help="directorio con los CSV de la etapa E (arena_tflm_esp_nn.py)")
    args = p.parse_args()
    extra = analizar_opciones_tflite(args.tflite)
    rutas = rutas_modelos(args.modelos, extra)
    modelos = list(rutas)
    if args.reutilizar_tamanos:
        previa = json.loads(args.reutilizar_tamanos.read_text(encoding="utf-8"))
        T, version_gcc, comandos = previa["tamanos_xtensa"], previa["compilador"], previa["comandos"]
        version_fb = tuple(previa["flatbuffers"]["version"])
        commit_fb = previa["flatbuffers"]["commit"]
    else:
        if not (args.compilacion and args.flatbuffers):
            p.error("hacen falta --compilacion y --flatbuffers (o --reutilizar-tamanos)")
        T, version_gcc, comandos, version_fb = compilar_sonda(args.compilacion, args.flatbuffers)
        comandos = {k: anonimizar(v, args.compilacion) for k, v in comandos.items()}
        repo_fb = args.flatbuffers.parent
        commit_fb = git_head(repo_fb) if (repo_fb / ".git").exists() else "desconocido"
        comandos = {k: v.replace(str(args.flatbuffers), "<FLATBUFFERS>/include")
                    .replace(str(args.flatbuffers).replace("\\", "/"), "<FLATBUFFERS>/include")
                    .replace(str(TOOLCHAIN), "<XTENSA>").replace(str(TOOLCHAIN).replace("\\", "/"), "<XTENSA>")
                    for k, v in comandos.items()}
    etapa_e = args.etapa_e
    heads = {f["modelo"]: f for f in leer_csv(etapa_e / "arena-por-modelo.csv")}
    scratch = {}
    for f in leer_csv(etapa_e / "scratch-por-capa.csv"):
        scratch.setdefault(f["modelo"], {})[int(f["paso"])] = int(f["scratch_64K_B"])
    filas_m, filas_c, filas_n = [], [], []
    for nombre in modelos:
        fila, c, n = analizar(nombre, rutas[nombre], T, heads[nombre], scratch.get(nombre, {}))
        filas_m.append(fila)
        filas_c += c
        filas_n += n
        print(f"{nombre:28s} cola={fila['cola_persistente_final_B']:7d} prepare={fila['requisito_prepare_B']:7d} "
              f"plan={fila['requisito_planificacion_B']:7d} final={fila['requisito_final_B']:7d} "
              f"arena={fila['arena_minima_estimada_B']:7d} ({fila['fase_limitante']})")
    args.salida.mkdir(parents=True, exist_ok=True)
    escribir(args.salida / "arena-minima-por-modelo.csv", filas_m)
    escribir(args.salida / "persistente-por-concepto.csv", filas_c)
    escribir(args.salida / "prepare-por-nodo.csv", filas_n)
    blobs = {r: {f: subprocess.run(["git", "-C", str(UP / r), "rev-parse", f"HEAD:{f}"], capture_output=True,
                                   text=True).stdout.strip() for f in fs} for r, fs in FUENTES.items()}
    procedencia = dict(
        fecha=datetime.date.today().isoformat(), host=platform.platform(), python=sys.version.split()[0],
        compilador=version_gcc, banderas=BANDERAS, comandos=comandos,
        commits={r: git_head(UP / r) for r in ("tflite-micro", "esp-tflite-micro", "esp-nn")},
        flatbuffers=dict(version=list(version_fb), commit=commit_fb,
                         origen="https://github.com/google/flatbuffers etiqueta v25.9.23 (solo cabeceras)"),
        blobs_fuentes=blobs,
        blobs_coinciden=[f for f in FUENTES["tflite-micro"]
                         if blobs["tflite-micro"][f] == blobs["esp-tflite-micro"][f]],
        blobs_glue={f: subprocess.run(["git", "-C", str(UP / "esp-tflite-micro"), "rev-parse", f"HEAD:{f}"],
                                      capture_output=True, text=True).stdout.strip() for f in GLUE},
        sha256_scripts={f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in (SONDA, Path(__file__))},
        entrada_etapa_E={f: hashlib.sha256((etapa_e / f).read_bytes()).hexdigest()
                         for f in ("arena-por-modelo.csv", "scratch-por-capa.csv")},
        tamanos_xtensa=T, max_scratch_por_op=MAX_SCRATCH_POR_OP,
        modelos={f["modelo"]: f["sha256"] for f in filas_m})
    (args.salida / "procedencia.json").write_text(json.dumps(procedencia, indent=2, ensure_ascii=False) + "\n",
                                                  encoding="utf-8")


if __name__ == "__main__":
    principal()
