# Artículo científico

Versión final del manuscrito, en inglés y en español, con las correcciones de la revisión del Entregable 4 (2026-12-15).

**Bit-Exact Comparison of Rust and C++ Inference Engines for Visual Tiny Machine Learning on a Low-Cost Microcontroller**

| Archivo | Contenido |
|---|---|
| [`latex/main.pdf`](latex/main.pdf) | Artículo en **inglés**: formato IEEE de conferencia, A4, 10 páginas |
| [`latex/main.tex`](latex/main.tex) | Fuente LaTeX en inglés (clase `IEEEtran`, opciones `conference,a4paper`) |
| [`latex/main_es.pdf`](latex/main_es.pdf) | Artículo en **español**: mismo contenido, formato y resultados |
| [`latex/main_es.tex`](latex/main_es.tex) | Fuente LaTeX en español (`babel` con opción `spanish`) |
| [`latex/figuras/`](latex/figuras) | Figuras en inglés generadas en MATLAB; idénticas a [`results/graficas-matlab/articulo/`](../results/graficas-matlab/articulo) |
| [`latex/figuras-es/`](latex/figuras-es) | Figuras en español; idénticas a [`results/graficas-matlab/articulo-es/`](../results/graficas-matlab/articulo-es) |

## Correcciones de la revisión del Entregable 4

- Las secciones VII y VIII se unieron en **VII. Conclusions and Future Work**.
- El Abstract ya no usa los símbolos «+» ni «/» («TFLM and ESP-NN», «C and C++»).
- Los encabezados de columna de la TABLE I están en cursiva.
- El eje Y de la Fig. 8 dice «Latency ratio».
- En la Fig. 5 los nombres de los modelos son más grandes y la leyenda ya no tapa las barras.
- En la Fig. 6 se reubicaron las etiquetas para que no se superpongan.

El alcance del artículo termina en la clasificación con Wake Vision. Las pruebas posteriores de detección y conteo de personas en NEUROYAMS LAB no forman parte de él.

## Compilar

Desde `paper/latex/`, con una distribución TeX que incluya `IEEEtran` (MiKTeX o TeX Live):

```bash
pdflatex main.tex      # inglés
pdflatex main.tex
pdflatex main_es.tex   # español
pdflatex main_es.tex
```

La segunda pasada resuelve las referencias cruzadas. Las figuras de la arquitectura se dibujan con TikZ dentro de `main.tex`. Las demás se regeneran con [`results/graficas-matlab/graficas_neuroyams_en.m`](../results/graficas-matlab/graficas_neuroyams_en.m) (inglés) y [`results/graficas-matlab/graficas_neuroyams_es_articulo.m`](../results/graficas-matlab/graficas_neuroyams_es_articulo.m) (español).
