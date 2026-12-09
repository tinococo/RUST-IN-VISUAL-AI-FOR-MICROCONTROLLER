"""Vista HTML local de las tablas calculadas y del diagrama SVG del grafo."""
from html import escape
import json


def table(rows, fields):
    heading = "".join(f"<th>{escape(key)}</th>" for key in fields)
    body = []
    for record in rows:
        cells = "".join(f"<td>{escape(str(record[key]))}</td>" for key in fields)
        body.append(f"<tr>{cells}</tr>")
    return f'<div class="tabla"><table><thead><tr>{heading}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def render(dest, rows, tensors, memory, reuse, summary, nombre="TinyissimoYOLO V8", posiciones=336):
    peak = max(memory, key=lambda item: item["bytes_simultaneos"])
    names = json.loads(peak["vivos"])
    at_peak = [t for t in tensors if t["tensor"] in names]
    long_lived = sorted((t for t in tensors if t["clase"] == "activación"), key=lambda t:t["ultimo_uso"] - t["productor"], reverse=True)[:6]
    sections = [
        ("Nodos", rows, ["paso","operador","nombre","entradas","salidas","formas_salida","coeficientes_conv","MAC_conv","atributos"]),
        ("Tensores", tensors, ["tensor","forma","tipo","bytes","clase","productor","ultimo_uso","consumidores"]),
        ("Memoria por paso", memory, ["paso","operador","bytes_simultaneos","vivos"]),
        ("Buffers candidatos", reuse, ["paso","salida","candidato","ultimo_uso","capacidad_B","necesarios_B","modalidad"])
    ]
    parts = ["""<!DOCTYPE html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>MODELO · Grafo ONNX</title>
<style>*{box-sizing:border-box}body{font:16px/1.5 system-ui,sans-serif;margin:auto;padding:2rem;max-width:100rem;color:#182e35;background:#f7faf9}h1,h2{line-height:1.2}a{color:#00677b}details{margin:1em 0}summary{cursor:pointer;font-weight:650}input{font:inherit;padding:.4em;margin:.5em}table{border-collapse:collapse;background:white;font:14px/1.35 system-ui}.tabla{max-height:65vh;overflow:auto}th,td{border:1px solid #d3dfdf;padding:.4em .6em;text-align:left}th{position:sticky;top:0;background:#dfebed}td{max-width:52rem;overflow-wrap:anywhere}iframe{width:100%;height:45vh;background:white;border:1px solid #c7d2d3}</style>
<main><h1>MODELO · Grafo ONNX</h1>""".replace("MODELO", escape(nombre)),
        f"<p>Entrada FP32 1 × 3 × 128 × 128. La red produce 24 valores por cada una de las {posiciones} posiciones. Sus {len(rows)} nodos contienen {summary['MAC_conv']:,} MAC nominales de convolución.</p>".replace(","," "),
        '<p><a href="resumen.json">Versiones, hashes y validación numérica</a> · <a href="nodos.csv">Nodos CSV</a> · <a href="tensores.csv">Tensores CSV</a> · <a href="memoria.csv">Memoria CSV</a> · <a href="reutilizacion.csv">Reutilización CSV</a></p>',
        '<h2>Dependencias entre operadores</h2><p>La lectura avanza hacia abajo. Una línea sale del borde derecho del productor y vuelve al borde del consumidor por encima de su centro. Cada bifurcación conserva el mismo tensor. Las entradas externas y los inicializadores se identifican por nombre en la tabla de nodos. El SVG incluye los nombres completos al pasar el puntero.</p><iframe title="Grafo de todos los operadores" src="grafo.svg"></iframe> <a href="grafo.svg">Abrir el grafo completo</a>',
        f"<h2>Pico de activaciones</h2><p>En el paso {peak['paso']} ({peak['operador']}) coinciden {len(names)} buffers, con un total de <b>{peak['bytes_simultaneos']} bytes</b>. El orden es el serial del archivo. La salida se reserva antes de liberar las entradas. Los intervalos incluyen el último consumidor.</p>",
        table(at_peak, ["tensor","forma","bytes","productor","ultimo_uso"]),
        '<p>En la primera SiLU, el resultado de Conv alimenta tanto Sigmoid como Mul. Sobrescribir la entrada al evaluar Sigmoid destruiría uno de los dos factores del producto. En el Mul ambos factores alcanzan su último uso. Un kernel elemental con propiedad exclusiva podría depositar el producto en uno de ellos.</p><h2>Activaciones con mayor distancia al último uso</h2><p>El consumidor de índice más alto determina la liberación. Por ejemplo, un Concat posterior puede conservar una escala del backbone durante todos los operadores de una rama intermedia. Los índices remiten a la tabla de nodos.</p>',
        table(long_lived, ["tensor","bytes","productor","ultimo_uso","consumidores"]),
        '<p>El cálculo materializa las salidas, incluidas las posibles vistas. Excluye inicializadores, Constant y sus Identity, alineamiento, scratch, stack, empaquetado de pesos y fragmentación. Es un escenario de ejecución concreto. Una fusión o vista reduce el pico lógico y el runtime puede añadir espacio de trabajo. La sesión instrumentada de ONNX Runtime retiene todos los intermedios para verificar sus dimensiones y tipos. Su memoria es ajena a esta estimación.</p>',
        '<p>Cada fila de reutilización es una posibilidad individual. Para reutilizar por intervalo, el último lector debe haber terminado. Para escritura in-place también se requiere propiedad exclusiva, ausencia de alias vivos, disposición compatible y un kernel que permita escribir sobre su entrada. Los emparejamientos requieren una asignación global antes de poder acumular ahorros.</p>'
    ]
    for title, data, columns in sections:
        parts.extend([f'<details><summary>{title} ({len(data)})</summary><label>Buscar <input type="search" oninput="filtrar(this)"></label>', table(data,columns), '</details>'])
    parts.append("""</main><script>function filtrar(input){const q=input.value.toLowerCase();for(const row of input.closest('details').querySelectorAll('tbody tr'))row.hidden=!row.textContent.toLowerCase().includes(q)}</script></html>""")
    (dest / "grafo.html").write_text("\n".join(parts), encoding="utf-8")
