# Artículo científico

Versión final del manuscrito, aprobada por el equipo para su publicación en este repositorio (2026-12-14).

**Bit-Exact Comparison of Rust and C++ Inference Engines for Visual Tiny Machine Learning on a Low-Cost Microcontroller**

| Archivo | Contenido |
|---|---|
| [`latex/main.pdf`](latex/main.pdf) | Artículo compilado: formato IEEE de conferencia, A4, 10 páginas |
| [`latex/main.tex`](latex/main.tex) | Fuente LaTeX (clase `IEEEtran`, opciones `conference,a4paper`) |
| [`latex/figuras/`](latex/figuras) | Figuras generadas en MATLAB; idénticas, píxel a píxel, a [`results/graficas-matlab/articulo/`](../results/graficas-matlab/articulo) |

El alcance del artículo termina en la clasificación con Wake Vision. Las pruebas posteriores de detección y conteo de personas en NEUROYAMS LAB no forman parte de él.

## Compilar

Desde `paper/latex/`, con una distribución TeX que incluya `IEEEtran` (MiKTeX o TeX Live):

```bash
pdflatex main.tex
pdflatex main.tex
```

La segunda pasada resuelve las referencias cruzadas. Las figuras de la arquitectura se dibujan con TikZ dentro de `main.tex`. Las demás se regeneran con [`results/graficas-matlab/graficas_neuroyams_en.m`](../results/graficas-matlab/graficas_neuroyams_en.m).
