"""Pruebas del planificador de TFLM reproducido en planificador_tflm.py.

Uso: python -I -m unittest scripts/vision/test_planificador_tflm.py  (desde scripts/vision o con ese directorio en sys.path)

Los tres primeros casos son los de upstream/tflite-micro@c30ea54c,
tensorflow/lite/micro/memory_planner/greedy_memory_planner_test.cc, con sus valores esperados.
El último es un contraejemplo en el que el greedy genérico de analizar_tflite.arena_greedy y el de TFLM
difieren. Su resultado (80 B y offsets [0, 32, 0, 64]) se comprobó con greedy_memory_planner.cc
compilado sin cambios (shim scripts/vision/arena_tflm_esp_nn_planner.cc).
"""
import unittest

from planificador_tflm import alinear, arena_tflm, greedy_tflm


def greedy_generico(tam, primero, ultimo):
    """Misma regla que analizar_tflite.arena_greedy: orden (-bytes, productor) y primer hueco."""
    colocados = []
    for i in sorted(range(len(tam)), key=lambda i: (-tam[i], primero[i])):
        conflictos = sorted((o, e) for j, o, e in colocados
                            if max(primero[j], primero[i]) <= min(ultimo[j], ultimo[i]))
        off = 0
        for ini, fin in conflictos:
            if off + tam[i] <= ini:
                break
            off = max(off, fin)
        colocados.append((i, off, off + tam[i]))
    return max(e for _, _, e in colocados)


class PlanificadorTflm(unittest.TestCase):
    def test_reutilizacion_simple(self):                      # greedy_memory_planner_test.cc:94-106
        self.assertEqual(greedy_tflm([10, 20], [0, 2], [1, 3]), (20, [0, 0]))

    def test_varios_buferes(self):                            # greedy_memory_planner_test.cc:112-138
        maximo, offsets = greedy_tflm([10, 20, 30, 40, 50], [0, 1, 2, 3, 0], [1, 2, 3, 4, 1])
        self.assertEqual(offsets, [50, 70, 40, 0, 0])
        self.assertEqual(maximo, 90)

    def test_solapamiento(self):                              # greedy_memory_planner_test.cc:189-197
        self.assertEqual(greedy_tflm([100, 50, 20], [0, 2, 1], [1, 3, 2])[0], 120)

    def test_desempate_distinto_del_generico(self):
        tam, primero, ultimo = [32, 32, 32, 16], [0, 1, 3, 0], [0, 3, 4, 2]
        self.assertEqual(greedy_tflm(tam, primero, ultimo), (80, [0, 32, 0, 64]))
        self.assertEqual(greedy_generico(tam, primero, ultimo), 64)

    def test_alineacion_y_orden_de_creacion(self):
        self.assertEqual(alinear(1), 16)
        self.assertEqual(alinear(16), 16)
        # 17 B y 32 B ocupan lo mismo una vez alineados: con el orden de CreatePlan
        # (tensores y después scratch), ambos coexisten y la arena es 64 B.
        tensores = [dict(bytes=17, primero=0, ultimo=1)]
        self.assertEqual(arena_tflm(tensores, [dict(bytes=32, ambito=1)]), 64)


if __name__ == "__main__":
    unittest.main()
