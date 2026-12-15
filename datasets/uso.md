# Registro de uso de datasets

Este archivo distingue datasets usados en experimentos, datos descargados cuyo análisis está pendiente y candidatos que solo aparecen en protocolos. Los datos brutos permanecen en `D:\investigacion\NEUROYAMS-LAB\datasets\` fuera del repositorio; aquí se versionan metadatos y referencias reproducibles, nunca copias de los conjuntos.

## Uso experimental confirmado

| Dataset | Uso y alcance confirmado | Split / tamaño usado | Procedencia, licencia y evidencia |
|---|---|---|---|
| **Wake Vision** | Evaluación de exactitud en host para modelos de presencia de personas; evaluaciones registradas en Fase I. Algunas pruebas de equivalencia posteriores usan subconjuntos separados. | Test oficial. El split completo tiene 55 763 filas; se ignoró una etiqueta `person=-1`, por lo que la evaluación de exactitud usa n=55 762. El directorio local contiene 32 parquet (15 826 412 488 bytes), pero no todos los experimentos consumen el conjunto entero. | `Harvard-Edge/Wake-Vision`, revisión `bfa4325b0f695248c5c360ed6f83b0c9a133f093`, licencia CC BY 4.0 según metadatos de descarga. Procedencia y hashes en `results/fases/fase1/fase1-3chan/exactitud-wake-vision/`; metodología y límites en `docs/model-analysis/fase1-3chan.md`. |
| **TinyAgri** | Evaluación de Nano-U en host y en placa, y comparaciones de máscaras/resolvedores. Botanic Garden sobre TinyAgri se registra solo como prueba fuera de dominio/equivalencia; no como medición de exactitud. | Test: 181 pares imagen/máscara (362 archivos), 82 690 555 bytes. El resto de particiones figura en el resumen upstream, pero no se considera usado aquí. | `federico-pizz/TinyAgri`, revisión `e05697c87b8076f3fb760aa59436fef4d89b7b27`, MIT según la ficha del dataset. Manifiesto con hashes por imagen original y procesada: `results/fases/fase1/fase1-nanou/manifiesto-tinyagri-test.csv`; resumen en `docs/model-analysis/fase1-nanou.md` §5.2 y medición física en `docs/model-analysis/mcu-fase1-3chan.md` §4.2. SHA-256 del manifiesto: `e923959b38b949ed4112a73e1c5bb5e5a9731a93628ae25b7e0e8ed00eaa96e0`. |
| **BloodMNIST** | Prueba de ingeniería del prototipo: entrenamiento, evaluación de validación, calibración y fixtures de inferencia. No es evaluación clínica ni benchmark final. | Train para entrenar/calibrar; validation para evaluar; ocho fixtures de validación, uno por clase. El split test no se usó. | Descarga de MedMNIST desde Zenodo; CC BY 4.0 (citar MedMNIST y Acevedo et al.). SHA-256 del archivo: `062023e186f537e26b3c21ea3b2614ddfc475e8a14825dfd20663bbb7e37bddc`; seed 42. Evidencia: `docs/methodology/protocolos-iniciales/prototype-validation.md` y `firmware/neuroyam-esp32s3/generated/manifest.json`. Los datos y artefactos generados son locales/ignorados. |
| **MOT17** (conteo de personas) | Conteo de personas por fotograma y mAP50 de personas, en el PC, para los detectores Swift-YOLO 192 y tinyengine-detection. Es una evaluación de **pocas y muchas personas**, con separación por altura de la persona. | 7 de las 21 secuencias de entrenamiento de la variante FRCNN (MOT17-02, -04, -05, -09, -10, -11, -13): 5 316 fotogramas y 112 297 anotaciones evaluables (personas con `consider` distinto de 0 y clase 1). Las anotaciones de las clases distractoras (2, 7, 8 y 12) se excluyen. | Archivo `MOT17.zip` (5 860 214 001 bytes) fuera del repositorio, con SHA-256 en `results/fases/fase1/detector-personas/conteo-host-2026-12-09/auditoria-sha256.csv`. Licencia **CC BY-NC-SA 3.0**: uso académico, sin redistribuir imágenes. Resultados: `docs/model-analysis/detector-personas.md` y `results/fases/fase1/detector-personas/`. |


## Imágenes de prueba de TFLM (carrera en el laboratorio)

| Dataset | Uso y alcance confirmado | Split / tamaño usado | Procedencia, licencia y evidencia |
|---|---|---|---|
| **Imágenes `person.bmp` y `no_person.bmp`** de TFLM | Carrera C++ frente a Rust en la placa (100 fotogramas por caso). Son imágenes de demostración, no de evaluación de exactitud. | 2 imágenes, 100 fotogramas cada una y motor, sobre el firmware B3-v2 (2026-12-09). | `tensorflow/lite/micro/examples/person_detection/testdata/` del repositorio `tflite-micro` (commit `c30ea54c`), licencia Apache 2.0 del proyecto. Resultados: `results/laboratorio/neuroyams-lab/2026-12-09-carrera-placa/`. |

## Candidatos propuestos, sin uso local confirmado

- **COCO val2017:** propuesto para evaluar detección de personas; no se encontró una copia local ni evidencia de evaluación propia. Sus cifras publicadas en fuentes externas no son resultados de este proyecto.
- **Visual Wake Words, CIFAR-10, PASCAL VOC y Peripheral Blood Cell:** candidatos de protocolo, sin uso experimental local confirmado.
- **ImageNet:** se menciona como requisito de pesos/modelos, pero no se encontró evidencia de uso local para estos experimentos.
- **Botanic Garden:** los documentos registran una limitación de licencia/partición; no debe presentarse como evaluación válida. Su aplicación a TinyAgri solo aparece como prueba fuera de dominio.
- **SSPerson** (dataset de entrenamiento de Swift-YOLO, Roboflow): licencia sin verificar (la página devolvió 403). Solo se usa para entender el modelo; no se descarga ni se evalúa con él.

La matriz de candidatos y sus protocolos está en [`selection.md`](selection.md). Distingue siempre resultados medidos aquí, datos descargados sin evaluar y cifras tomadas de literatura.
