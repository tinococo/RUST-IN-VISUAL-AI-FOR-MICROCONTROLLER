# Registro de uso de datasets

Este archivo distingue datasets usados en experimentos, datos descargados cuyo análisis está pendiente y candidatos que solo aparecen en protocolos. Los datos brutos permanecen en `D:\investigacion\NEUROYAMS-LAB\datasets\` fuera del repositorio; aquí se versionan metadatos y referencias reproducibles, nunca copias de los conjuntos.

## Uso experimental confirmado

| Dataset | Uso y alcance confirmado | Split / tamaño usado | Procedencia, licencia y evidencia |
|---|---|---|---|
| **Wake Vision** | Evaluación de exactitud en host para modelos de presencia de personas; evaluaciones registradas en Fase I. Algunas pruebas de equivalencia posteriores usan subconjuntos separados. | Test oficial. El split completo tiene 55 763 filas; se ignoró una etiqueta `person=-1`, por lo que la evaluación de exactitud usa n=55 762. El directorio local contiene 32 parquet (15 826 412 488 bytes), pero no todos los experimentos consumen el conjunto entero. | `Harvard-Edge/Wake-Vision`, revisión `bfa4325b0f695248c5c360ed6f83b0c9a133f093`, licencia CC BY 4.0 según metadatos de descarga. Procedencia y hashes en `results/fases/fase1/fase1-3chan/exactitud-wake-vision/`; metodología y límites en `docs/model-analysis/fase1-3chan.md`. |
| **TinyAgri** | Evaluación de Nano-U en host y en placa, y comparaciones de máscaras/resolvedores. Botanic Garden sobre TinyAgri se registra solo como prueba fuera de dominio/equivalencia; no como medición de exactitud. | Test: 181 pares imagen/máscara (362 archivos), 82 690 555 bytes. El resto de particiones figura en el resumen upstream, pero no se considera usado aquí. | `federico-pizz/TinyAgri`, revisión `e05697c87b8076f3fb760aa59436fef4d89b7b27`, MIT según la ficha del dataset. Manifiesto con hashes por imagen original y procesada: `results/fases/fase1/fase1-nanou/manifiesto-tinyagri-test.csv`; resumen en `docs/model-analysis/fase1-nanou.md` §5.2 y medición física en `docs/model-analysis/mcu-fase1-3chan.md` §4.2. SHA-256 del manifiesto: `e923959b38b949ed4112a73e1c5bb5e5a9731a93628ae25b7e0e8ed00eaa96e0`. |
| **BloodMNIST** | Prueba de ingeniería del prototipo: entrenamiento, evaluación de validación, calibración y fixtures de inferencia. No es evaluación clínica ni benchmark final. | Train para entrenar/calibrar; validation para evaluar; ocho fixtures de validación, uno por clase. El split test no se usó. | Descarga de MedMNIST desde Zenodo; CC BY 4.0 (citar MedMNIST y Acevedo et al.). SHA-256 del archivo: `062023e186f537e26b3c21ea3b2614ddfc475e8a14825dfd20663bbb7e37bddc`; seed 42. Evidencia: `experiments/prototype-validation.md` y `firmware/neuroyam-esp32s3/generated/manifest.json`. Los datos y artefactos generados son locales/ignorados. |

## Descargado, pendiente de evaluación

| Dataset | Estado | Procedencia y límites |
|---|---|---|
| **MOT17** | Archivo ZIP descargado localmente (5 860 214 001 bytes); medición de los detectores y conteo aún pendientes. | `D:\investigacion\NEUROYAMS-LAB\datasets\mot17\MOT17.zip`; `descarga.log` registra 100 %. 21 secuencias de entrenamiento con ground truth; CC BY-NC-SA 3.0. El plan propone mAP50 y MAE del conteo. No se han registrado resultados propios. Ver `docs/model-analysis/detector-personas.md` § evaluación pendiente. |

## Candidatos propuestos, sin uso local confirmado

- **COCO val2017:** propuesto para evaluar detección de personas; no se encontró una copia local ni evidencia de evaluación propia. Sus cifras publicadas en fuentes externas no son resultados de este proyecto.
- **Visual Wake Words, CIFAR-10, PASCAL VOC y Peripheral Blood Cell:** candidatos de protocolo, sin uso experimental local confirmado.
- **ImageNet:** se menciona como requisito de pesos/modelos, pero no se encontró evidencia de uso local para estos experimentos.
- **Botanic Garden:** los documentos registran una limitación de licencia/partición; no debe presentarse como evaluación válida. Su aplicación a TinyAgri solo aparece como prueba fuera de dominio.

La matriz de candidatos y sus protocolos está en [`selection.md`](selection.md). Distingue siempre resultados medidos aquí, datos descargados sin evaluar y cifras tomadas de literatura.
