"""Planificador de memoria de TFLM reproducido en Python: vidas de AllocationInfoBuilder y GreedyMemoryPlanner.

Fuente (solo lectura): NEUROYAMS-LAB/upstream/tflite-micro@c30ea54c. Los archivos citados tienen el
mismo blob de Git que la copia de esp-tflite-micro@131773e6 (docs/model-analysis/arena-tflm-esp-nn.md, §1).

Es un comportamiento **específico de TFLM** y se distingue del greedy genérico de
analizar_tflite.arena_greedy, que es un primer hueco por tamaño sin alinear con desempate por productor:
- TFLM ordena por tamaño ya alineado a 16 B (micro_allocator.cc:112-113).
- Con tamaños iguales coloca primero el búfer añadido más tarde: los ids se escriben desde la cola
  (greedy_memory_planner.cc:175-189) y ReverseSortInPlace es una burbuja estable (:43-59).
- Los tensores se añaden por índice y después los scratch por orden de petición (micro_allocator.cc:105-126).

scripts/vision/arena_tflm_esp_nn.py valida este módulo contra greedy_memory_planner.cc compilado sin
cambios. test_planificador_tflm.py reproduce los casos de greedy_memory_planner_test.cc.
"""
import numpy as np

ALINEACION = 16                                  # micro_arena_constants.h:24
# TfLiteTypeSizeOf de los tipos que aparecen como activaciones (enumeración TensorType del esquema).
BYTES_TIPO_TFLM = {0: 4, 1: 2, 2: 4, 3: 1, 4: 8, 6: 1, 7: 2, 9: 1, 10: 8, 15: 4, 16: 2}


def alinear(n):
    return -(-int(n) // ALINEACION) * ALINEACION


def constante(modelo, tensor):
    b = modelo.buffers[tensor.buffer] if tensor.buffer < len(modelo.buffers) else None
    return b is not None and b.data is not None and len(b.data) > 0


def vidas_tflm(modelo, subgrafo=0):
    """Tensores que planifica TFLM y sus vidas, según AllocationInfoBuilder (micro_allocation_info.cc).

    - Se planifican los tensores sin datos constantes, no variables y de tamaño distinto de 0 (:203-206).
    - Las entradas del subgrafo nacen y se usan en el ámbito 0 (:247-256).
    - El operador i abre el ámbito i+1: sus salidas nacen ahí y sus entradas y salidas se usan por última
      vez ahí (:258-298).
    - Las salidas del subgrafo llegan hasta el último ámbito (:322-331).
    Devuelve (tensores, n_ambitos). Cada tensor es un dict con id, nombre, bytes, primero y ultimo, en orden
    de índice, que es el orden de CreatePlan.
    """
    sg = modelo.subgraphs[subgrafo]
    if any(t.isVariable for t in sg.tensors):
        raise ValueError("tensores variables: no modelados")
    meta = [m.name.decode() if isinstance(m.name, (bytes, bytearray)) else m.name for m in (modelo.metadata or [])]
    if "OfflineMemoryAllocation" in meta:
        raise ValueError("plan offline en metadatos: no modelado")
    nt = len(sg.tensors)
    primero, ultimo = [-1] * nt, [-1] * nt
    ambito = 0
    for i in (sg.inputs if sg.inputs is not None else []):
        if primero[i] == -1:
            primero[i] = ambito
        ultimo[i] = ambito
    for op in sg.operators:
        ambito += 1
        ent = [int(x) for x in (op.inputs if op.inputs is not None else [])]
        sal = [int(x) for x in (op.outputs if op.outputs is not None else [])]
        for i in sal:
            if primero[i] == -1:
                primero[i] = ambito
        for i in ent:
            if i >= 0:
                ultimo[i] = ambito
        for i in sal:
            ultimo[i] = ambito
    for i in (sg.outputs if sg.outputs is not None else []):
        if primero[i] == -1:
            primero[i] = ambito
        ultimo[i] = ambito
    tensores = []
    for i, t in enumerate(sg.tensors):
        if constante(modelo, t):
            continue
        if t.type not in BYTES_TIPO_TFLM:
            raise ValueError(f"tensor {i}: tipo {t.type} sin tamaño modelado")
        forma = [int(x) for x in (t.shape if t.shape is not None else [])]
        nbytes = int(np.prod(forma or [1])) * BYTES_TIPO_TFLM[t.type]          # memory_helpers.cc:83-100
        if nbytes == 0:
            continue
        nombre = t.name.decode() if isinstance(t.name, (bytes, bytearray)) else (t.name or f"t{i}")
        tensores.append(dict(id=i, nombre=nombre, bytes=nbytes, primero=primero[i], ultimo=ultimo[i]))
    return tensores, ambito


def greedy_tflm(tam, primero, ultimo):
    """GreedyMemoryPlanner::CalculateOffsetsIfNeeded y GetMaximumMemorySize (greedy_memory_planner.cc:163-331).

    tam, primero y ultimo van en orden de AddBuffer. tam ya debe estar alineado; CreatePlan lo alinea antes.
    Devuelve (máximo, offsets).
    """
    n = len(tam)
    if n == 0:
        return 0, []
    ids = sorted(range(n)[::-1], key=lambda b: -tam[b])    # cola invertida + burbuja estable descendente
    offsets = [-1] * n
    offsets[ids[0]] = 0
    lista = [(0, ids[0])]                                  # búferes colocados, por offset
    for b in ids[1:]:
        f, l, s = primero[b], ultimo[b], tam[b]
        cand, fin_previo, colocado = 0, None, False
        for off, e in lista:
            if primero[e] > l or f > ultimo[e]:            # DoesEntryOverlapInTime (:120-132)
                continue
            if fin_previo is not None:
                cand = max(cand, fin_previo)
            if off - cand >= s:                            # primer hueco suficiente (:254-258)
                colocado = True
                break
            fin_previo = off + tam[e]
        if not colocado and fin_previo is not None:
            cand = max(cand, fin_previo)
        offsets[b] = cand
        pos = next((k for k, (off, _) in enumerate(lista) if off > cand), len(lista))   # tras los de igual offset (:280-309)
        lista.insert(pos, (cand, b))
    return max(offsets[b] + tam[b] for b in range(n)), offsets


def arena_tflm(tensores, scratch=()):
    """Head de la arena: tensores en orden de índice y después scratch (dict con bytes y ambito)."""
    bufs = [(t["bytes"], t["primero"], t["ultimo"]) for t in tensores]
    bufs += [(s["bytes"], s["ambito"], s["ambito"]) for s in scratch]
    maximo, _ = greedy_tflm([alinear(b) for b, _, _ in bufs], [f for _, f, _ in bufs], [u for _, _, u in bufs])
    return maximo
