import unittest
from simular_arena import Tensor, alinear, coexisten, colocar, conflictos, resolver, verificar, volumen


class PlanesDeMemoria(unittest.TestCase):
    def test_extremos_inclusivos(self):
        a, b = Tensor("rama", 1, 4, 3), Tensor("salida", 4, 6, 5)
        self.assertTrue(coexisten(a, b))
        self.assertEqual(volumen([a, b], 4), 12)
        with self.assertRaises(ValueError):
            verificar([a,b], {a:0,b:0}, 4)

    def test_reutilizacion_y_alineamiento(self):
        a, b = Tensor("a", 0, 0, 15), Tensor("b", 1, 2, 31)
        plan = colocar([a,b], 16)
        self.assertEqual(plan[a], plan[b])
        self.assertEqual(verificar([a,b], plan, 16), 32)
        self.assertEqual(alinear(1,16), 16)

    def test_salto_hasta_ultimo_consumidor(self):
        a = Tensor("skip", 0, 9, 32)
        b, c = Tensor("b", 1, 2, 16), Tensor("c", 3, 4, 16)
        ts = [a,b,c]
        grafo = conflictos(ts)
        self.assertEqual(grafo.number_of_edges(), 2)
        plan, estado, cota, _ = resolver(grafo, 16, colocar(ts, 16), 1.0)
        self.assertEqual(estado, "OPTIMAL")
        self.assertEqual(cota, verificar(ts, plan, 16))
        self.assertEqual(cota, 48)
        self.assertEqual(plan[b], plan[c])

    def test_offset_mal_alineado(self):
        t = Tensor("unaligned", 0, 0, 16)
        with self.assertRaises(ValueError):
            verificar([t], {t:1}, 16)


if __name__ == "__main__":
    unittest.main()
