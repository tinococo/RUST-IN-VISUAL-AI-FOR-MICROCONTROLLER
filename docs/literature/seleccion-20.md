# Las 20 referencias seleccionadas de NEUROYAMS

## Alcance y procedencia

Transcripción de la tabla bibliográfica consolidada del Entregable 1 del equipo (Paper del Mes, IEEE Computer Society PUCP), registrada el 4 de diciembre de 2026. Conserva la numeración, los datos bibliográficos, los enlaces y los criterios de selección del documento original. Las categorías se añadieron para organizar la investigación; no constituyen una evaluación definitiva de los artículos. Se omiten los nombres de integrantes y el enlace privado del documento.

**Estado:** selección del equipo, no auditoría independiente de metadatos ni revisión exhaustiva de textos completos. Los títulos, autores, años, DOI/URL y versiones se conservan como figuran en el entregable; posibles discrepancias deben resolverse en el Issue #13 antes de incorporar registros a `references.bib` (reservado para referencias verificadas). No se publican PDFs ni datos privados.

## Referencias y justificación

### [1] Revisión de visión embebida

M. Beltrán-Escobar, T. E. Alarcón, J. Y. Rumbo-Morales, S. López, G. Ortiz-Torres, y F. D. J. Sorcia-Vázquez, «A Review on Resource-Constrained Embedded Vision Systems-Based Tiny Machine Learning for Robotic Applications», Algorithms, vol. 17, n.o 11, p. 476, oct. 2024, doi: 10.3390/a17110476.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.3390/a17110476)
- **Año:** 2024
- **Criterio de selección:** Relevancia: Explica las dificultades de procesar imágenes con poca memoria. Nos ayuda a decidir cuánta RAM necesita el modelo para analizar una imagen.

### [2] Sistema visual ESP32

Y.-H. Chang, F.-C. Wu, y H.-W. Lin, «Design and Implementation of ESP32-Based Edge Computing for Object Detection», Sensors, vol. 25, n.o 6, p. 1656, mar. 2025, doi: 10.3390/s25061656.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.3390/s25061656)
- **Año:** 2025
- **Criterio de selección:** Similitud en el proyecto: Presenta un sistema de detección de objetos que utiliza un ESP32. Nos sirve como ejemplo para organizar la captura y el procesamiento de imágenes.

### [3] Revisión TinyML

S. Heydari y Q. H. Mahmoud, «Tiny Machine Learning and On-Device Inference: A Survey of Applications, Challenges, and Future Directions», Sensors, vol. 25, n.o 10, p. 3191, may 2025, doi: 10.3390/s25103191.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.3390/s25103191)
- **Año:** 2025
- **Criterio de selección:** Actualidad: Resume dificultades recientes al ejecutar IA directamente en un dispositivo. Ayuda a explicar qué debe cumplir nuestro modelo para procesar imágenes en la placa.

### [4] Revisión TinyML

R. Immonen y T. Hämäläinen, «Tiny Machine Learning for Resource-Constrained Microcontrollers», J. Sens., vol. 2022, pp. 1-11, nov. 2022, doi: 10.1155/2022/7437023.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.1155/2022/7437023)
- **Año:** 2022
- **Criterio de selección:** Relevancia: Estudia modelos de IA para microcontroladores con recursos limitados. Nos ayuda a elegir un modelo que quepa en la memoria disponible.

### [5] Comparación de firmware

B. Thapa et al., «Embedded Rust or C Firmware? Lessons from an Industrial Microcontroller Use Case with Ariel OS», 18 de mayo de 2026, arXiv: arXiv:2604.25679. doi: 10.48550/arXiv.2604.25679.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.48550/arXiv.2604.25679)
- **Año:** 2026
- **Criterio de selección:** Comparación directa: Compara programas escritos en Rust y C para un microcontrolador. Nos orienta sobre cómo comparar la memoria que ocupa cada versión al realizar la misma tarea.

### [6] Arquitectura y motor

J. Lin, W.-M. Chen, Y. Lin, J. Cohn, C. Gan, y S. Han, «MCUNet: Tiny Deep Learning on IoT Devices», en Advances in Neural Information Processing Systems, vol. 33, 2020.

- **DOI o URL:** [Fuente declarada](https://papers.nips.cc/paper/2020/hash/86c51678350f656dcc7f490a43946ee5-Abstract.html)
- **Año:** 2020
- **Criterio de selección:** Diseño del experimento: Muestra que el rendimiento depende tanto de la red como del programa que la ejecuta. Por eso usaremos el mismo modelo al comparar las dos versiones del código.

### [7] Motor Rust

M. Carnelos, F. Pasti, y N. Bellotto, «MicroFlow: An Efficient Rust-Based Inference Engine for TinyML», Internet of Things, vol. 30, art. 101498, 2025, doi: 10.1016/j.iot.2025.101498.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.1016/j.iot.2025.101498)
- **Año:** 2025
- **Criterio de selección:** Antecedente: Presenta una herramienta escrita en Rust para ejecutar modelos en microcontroladores. Es la fuente más cercana a lo que queremos implementar y evaluar.

### [8] Arquitecturas TinyML

C. Banbury et al., «MicroNets: Neural Network Architectures for Deploying TinyML Applications on Commodity Microcontrollers», en Proceedings of Machine Learning and Systems, vol. 3, 2021.

- **DOI o URL:** [Fuente declarada](https://proceedings.mlsys.org/paper_files/paper/2021/hash/c4d41d9619462c534b7b61d1f772385e-Abstract.html)
- **Año:** 2021
- **Criterio de selección:** Selección de modelos: Presenta redes diseñadas para microcontroladores. Nos da opciones para probar si una mejora en Rust funciona con más de un modelo.

### [9] Rust embebido

A. Sharma, S. Sharma, S. R. Tanksalkar, S. Torres-Arias, y A. Machiry, «Rust for Embedded Systems: Current State and Open Problems», en Proceedings of the 2024 on ACM SIGSAC Conference on Computer and Communications Security, Salt Lake City UT USA: ACM, dic. 2024, pp. 2296-2310. doi: 10.1145/3658644.3690275.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.1145/3658644.3690275)
- **Año:** 2024
- **Criterio de selección:** Relevancia para Rust: Identifica dificultades al usar Rust en dispositivos pequeños. Nos ayuda a anticipar problemas al elegir bibliotecas y adaptarlas a la placa.

### [10] Paralelización y motor Rust

Z. Huang, K. Schleiser, G. Myung, y E. Baccelli, «Ariel-ML: Computing Parallelization with Embedded Rust for Neural Networks on Heterogeneous Multi-core Microcontrollers», arXiv:2512.09800, 2025, versión 1, doi: 10.48550/arXiv.2512.09800.

- **DOI o URL:** [Fuente declarada](https://arxiv.org/abs/2512.09800v1)
- **Año:** 2025
- **Criterio de selección:** Técnicas de optimización: Estudia cómo repartir el cálculo de una red entre varios núcleos usando Rust. Nos sirve para probar si esa estrategia reduce el tiempo por imagen.

### [11] Motor de referencia C++

R. David et al., «TensorFlow Lite Micro: Embedded Machine Learning for TinyML Systems», en Proceedings of Machine Learning and Systems, vol. 3, 2021.

- **DOI o URL:** [Fuente declarada](https://proceedings.mlsys.org/paper_files/paper/2021/hash/6c44dc73014d66ba49b28d483a8f8b0d-Abstract.html)
- **Año:** 2021
- **Criterio de selección:** Línea base de comparación:Es el programa en C++ más usado para correr IA en microcontroladores. Lo usamos para medir si nuestra versión en Rust rinde igual o mejor con el mismo modelo.

### [12] Sistema visual de bajo consumo

K. Xu, H. Zhang, Y. Li, Y. Zhang, R. Lai, y Y. Liu, «An Ultra-Low Power TinyML System for Real-Time Visual Processing at Edge», IEEE Trans. Circuits Syst. II Express Briefs, vol. 70, n.o 7, pp. 2640-2644, jul. 2023, doi: 10.1109/TCSII.2023.3239044.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.1109/TCSII.2023.3239044)
- **Año:** 2023
- **Criterio de selección:** Eficiencia energética: Estudia cómo procesar imágenes en tiempo real con bajo consumo. Nos sirve para evaluar cuánta energía requiere cada imagen, además de cuánto tarda en procesarse.

### [13] Comparación de lenguajes

N. Dashdamirli, «Analyzing the Performance and Practicality of C, Rust, Python, and Lua Programming Languages for Developing Microcontroller Applications», en IEEE PCI, 2025, doi: 10.1109/PCI66488.2025.11219778.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.1109/PCI66488.2025.11219778)
- **Año:** 2025
- **Criterio de selección:** Comparación de lenguajes: Analiza el rendimiento y la facilidad de uso de cuatro lenguajes en microcontroladores. Nos ayuda a justificar la elección de Rust y a definir cómo comparar su rendimiento con C.

### [14] Arquitectura de detección

J. Moosmann, H. Müller, N. Zimmerman, G. Rutishauser, L. Benini, y M. Magno, «Flexible and Fully Quantized Lightweight TinyissimoYOLO for Ultra-Low-Power Edge Systems», IEEE Access, vol. 12, pp. 75093-75107, 2024, doi: 10.1109/ACCESS.2024.3404878.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.1109/ACCESS.2024.3404878)
- **Año:** 2024
- **Criterio de selección:** Modelo de referencia: Presenta un detector ligero y mide cuánto tiempo y energía necesita para localizar objetos. Aporta un modelo concreto que podríamos usar para probar nuestras optimizaciones en Rust.

### [15] Benchmark de detectores

S. Sah et al., «MCUBench: A Benchmark of Tiny Object Detectors on MCUs», 27 de septiembre de 2024, arXiv: arXiv:2409.18866. doi: 10.48550/arXiv.2409.18866.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.48550/arXiv.2409.18866)
- **Año:** 2024
- **Criterio de selección:** Método de comparación: Evalúa distintos detectores con las mismas imágenes en varios microcontroladores. Nos orienta para comprobar si una mejora en el código beneficia a más de un modelo.

### [16] Inferencia por parches

J. Lin, W.-M. Chen, H. Cai, C. Gan, y S. Han, «Memory-efficient Patch-based Inference for Tiny Deep Learning», en Advances in Neural Information Processing Systems, vol. 34, 2021.

- **DOI o URL:** [Fuente declarada](https://proceedings.neurips.cc/paper/2021/hash/1371bccec2447b5aa6d96d2a540fb401-Abstract.html)
- **Año:** 2021
- **Criterio de selección:** Ahorro de memoria: Muestra cómo procesar una imagen por partes para reducir la cantidad de datos que se guardan a la vez. Es una técnica que podríamos implementar en Rust y evaluar midiendo el uso máximo de RAM.

### [17] Cuantización de precisión mixta

J. Gong, L. Cheng, J. Nian, C. Liu, y H. Li, «MCU-MixQ: A HW/SW Co-optimized Mixed-precision Neural Network Design Framework for MCUs», ACM Trans. Embed. Comput. Syst., vol. 25, n.o 3, art. 41, may. 2026, doi: 10.1145/3803553.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.1145/3803553)
- **Año:** 2026
- **Criterio de selección:** Optimización del modelo: Estudia cómo usar distintas cantidades de bits en las capas de una red según el hardware disponible. Nos ayuda a decidir dónde reducir memoria y a comprobar cómo cambia la exactitud del modelo.

### [18] Dataset y benchmark

C. Banbury et al., «Wake Vision: A Large-scale, Diverse Dataset and Benchmark Suite for TinyML Person Detection», arXiv:2405.00892, versión 1, 2024, doi: 10.48550/arXiv.2405.00892.

- **DOI o URL:** [Fuente declarada](https://arxiv.org/abs/2405.00892v1)
- **Año:** 2024
- **Criterio de selección:** Datos disponibles: Ofrece imágenes etiquetadas según aparezca o no una persona. Podemos usar las mismas imágenes antes y después de optimizar el código para comprobar si cambian los aciertos.

### [19] Comparación de lenguajes en ESP32

I. Plauska, A. Liutkevičius, y A. Janavičiūtė, «Performance Evaluation of C/C++, MicroPython, Rust and TinyGo Programming Languages on ESP32 Microcontroller», Electronics, vol. 12, n.o 1, art. 143, 2023, doi: 10.3390/electronics12010143.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.3390/electronics12010143)
- **Año:** 2023
- **Criterio de selección:** Comparación en ESP32: Evalúa Rust y otros lenguajes en la misma familia de microcontroladores que usaremos. Nos sirve para diseñar pruebas de velocidad en una misma placa.

### [20] Arquitectura de segmentación

F. Pizzolato, F. Pasti, y N. Bellotto, «Nano-U: Efficient Terrain Segmentation for Tiny Robot Navigation», may. 2026, arXiv: arXiv:2605.10210. doi: 10.48550/arXiv.2605.10210.

- **DOI o URL:** [Fuente declarada](https://doi.org/10.48550/arXiv.2605.10210)
- **Año:** 2026
- **Criterio de selección:** Antecedente directo: Corre segmentación de imágenes en un ESP32-S3-CAM con Rust (MicroFlow). Es el ejemplo más parecido a nuestro proyecto.

## Aplicación al plan de investigación

| Línea | Referencias de la selección | Aplicación propuesta |
| --- | --- | --- |
| Estado del arte y restricciones | [1], [3], [4] | Establecer requisitos de RAM, latencia y exactitud. |
| Plataforma y energía | [2], [12], [19] | Diseñar pruebas para ESP32 y mediciones de consumo, si existe instrumentación. |
| Rust y motores de inferencia | [5], [7], [9], [10], [11], [13], [19] | Comparar implementaciones, operadores, asignaciones y kernels bajo condiciones controladas. |
| Arquitecturas candidatas | [6], [8], [14], [16], [20] | Reconstruir variantes concretas y justificar selección; no asumir equivalencia entre paper y repositorio. |
| Benchmarks y datasets | [15], [18] | Seleccionar detectores y modelos concretos; conservar evaluación independiente. MCUBench y Wake Vision no son arquitecturas individuales. |
| Optimización de RAM y precisión | [6], [7], [10], [11], [16], [17] | Investigar planificación de memoria, reutilización, parches, precisión mixta y paralelización. |

## Verificación pendiente

- [x] Contrastar los 20 registros con editorial, DOI o arXiv y registrar correcciones en #13: ver [verificación de las 20 referencias](verificacion-20.md) (4 de diciembre de 2026).
- [ ] Extraer metodología de cada estudio con referencia a página, tabla o sección; distinguir mediciones de propuestas.
- [ ] Vincular modelos, versiones, pesos y licencias a #5–#8 y técnicas a #14–#15.
- [ ] Definir comparaciones reproducibles en #12 y #18; no atribuir resultados de host al ESP32-S3.

La selección es un registro histórico de las 20 fuentes del entregable, no una restricción para ampliar la bibliografía ni una selección definitiva de arquitecturas. Los registros no verificados se mantienen separados de la bibliografía BibTeX validada.
