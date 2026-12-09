# Selección de datasets — Issue #11

Esta matriz conserva el anexo D1–D7 confirmado por el usuario. Describe candidatos y protocolos propuestos; no afirma que todos se hayan descargado ni evaluado. El estado real de uso está en [`uso.md`](uso.md). Los datasets no se agregan a las referencias bibliográficas como si fueran papers independientes.

Registro del anexo D1–D7 confirmado por el usuario. Se conserva el conjunto completo; los experimentos concretos y la selección de arquitecturas requieren revisión del equipo. Los datasets no se agregan a las 40 referencias como si fueran papers independientes.

| ID | Dataset | Tarea | Split y preparación propuestos | Métricas | Derechos |
| --- | --- | --- | --- | --- | --- |
| D1 | [Wake Vision](https://wakevision.ai/) | Clasificación binaria persona/no persona | Quality train, validation y test oficiales; tamaño y normalización del modelo elegido | Accuracy, balanced accuracy, recall, false-positive rate | Etiquetas CC BY 4.0; imágenes declaradas CC BY 2.0, verificar cada licencia |
| D2 | [Visual Wake Words](https://arxiv.org/abs/1906.05721) | Clasificación binaria persona/no persona | Splits de VWW derivados de COCO; seguir definición original de área y versión | Accuracy, recall, false-positive rate | Hereda las condiciones de COCO para imágenes; comprobar anotaciones |
| D3 | [CIFAR-10](https://www.cs.toronto.edu/~kriz/cifar.html) | Clasificación de diez clases, RGB 32×32 | 50 000 train y 10 000 test oficiales; separar validation exclusivamente de train con semilla fija | Accuracy, macro-F1 | Revisar derechos de imágenes antes de redistribución; no asumir licencia uniforme |
| D4 | [Microsoft COCO](https://cocodataset.org/) | Detección y segmentación | train2017/val2017; reservar validation como evaluación final si no se usa para ajustes; registrar transformaciones de cajas/máscaras | mAP50:95 para detección; AP de máscaras para segmentación de instancias | Anotaciones CC BY 4.0, imágenes según licencia individual |
| D5 | [PASCAL VOC](https://www.robots.ox.ac.uk/~vgg/projects/pascal/VOC/) | Clasificación, detección y segmentación | VOC2012 train/val oficiales; no mezclar con VOC2011 como test independiente | AP según protocolo VOC, mIoU para segmentación semántica | Condiciones de las imágenes originales de Flickr/MSRC |
| D6 | [MedMNIST v2](https://medmnist.com/v2) | Clasificación biomédica; BloodMNIST como prueba propuesta | BloodMNIST RGB 28×28, 11 959 train, 1 712 val, 3 421 test; usar split oficial | Accuracy, macro-F1; verificación numérica de inferencia | BloodMNIST CC BY 4.0; DermaMNIST tiene licencia distinta |
| D7 | [Células sanguíneas periféricas](https://data.mendeley.com/datasets/snkd93bnjr/1) | Clasificación de ocho tipos celulares | 17 092 imágenes JPG 360×363; conservar identificadores y evitar mezcla con D6 | Accuracy, macro-F1 | CC BY 4.0; dataset DOI 10.17632/snkd93bnjr.1; paper DOI 10.1016/j.dib.2020.105474 |

## Orden propuesto

1. D6 BloodMNIST: la prueba de ingeniería con imágenes pequeñas ya se realizó usando train, validation y fixtures; no es un modelo final ni diagnóstico clínico. El protocolo de esta tabla sigue sirviendo como referencia, mientras que el alcance realmente usado está en `uso.md`.
2. D1/D2: tarea de visión general, utilizando un modelo de presencia de personas y comparando runtimes con exactamente los mismos pesos e inputs. D1 ofrece modelos preentrenados en su Model Zoo; comprobar operadores, pesos, licencias y preprocesamiento.
3. D3: clasificación multiclase general.
4. D4/D5: detección/segmentación, cuando haya soporte de operadores y postprocesamiento.
5. D7: análisis de resolución y preprocesamiento; D6 deriva de D7 y no constituye evidencia independiente.

## Control experimental

No entrenar ni calibrar con test. Guardar identificadores, hashes, versión, orden de clases, split, resolución y transformación de cada imagen. No comparar directamente accuracy de clasificación, AP de detección y mIoU de segmentación. D2 procede de COCO: no tratar muestras solapadas como validación externa. D6/D7 comparten origen: evitar fuga por imagen y, si hay identificadores disponibles, por individuo. No publicar datos brutos ni pesos sin revisar licencias; mantener archivos locales ignorados. Documentar incertidumbre sobre procedencia cuando falte identificador de sujeto. No usar datos médicos como diagnóstico.

Fuentes adicionales: [MedMNIST metadata](https://github.com/MedMNIST/MedMNIST/blob/main/medmnist/info.py), [COCO terms](https://cocodataset.org/dataset/termsofuse.htm), [VOC2012](https://www.robots.ox.ac.uk/~vgg/projects/pascal/VOC/voc2012/), [VWW source](https://github.com/tensorflow/models/tree/master/research/slim/datasets).
