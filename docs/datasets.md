# Datasets

El repositorio ya contiene experimentos con datasets y distingue esos usos de los protocolos propuestos. Los datos brutos permanecen fuera de Git; se versionan procedencia, licencias, splits, hashes y referencias a la evidencia.

## Uso documentado

- **Wake Vision:** https://huggingface.co/datasets/Harvard-Edge/Wake-Vision evaluación de modelos de presencia de personas en el split test, con su alcance, exclusiones y hashes documentados.
- **TinyAgri:** https://huggingface.co/datasets/federico-pizz/TinyAgri evaluación de Nano-U en host y ESP32-S3 sobre 181 pares del split test.
- **BloodMNIST:** https://medmnist.com/v2  prueba de ingeniería del prototipo con train, validation y ocho fixtures; el split test no se usó.
- **MOT17:** evaluación en el PC de detectores y conteo de personas (Fase I). Quedó fuera del alcance final del artículo.

COCO val2017, Visual Wake Words, CIFAR-10, PASCAL VOC y Peripheral Blood Cell siguen como candidatos sin uso experimental local confirmado. Las cifras publicadas en artículos no representan mediciones propias.

El registro completo con revisiones, licencias y rutas de evidencia está en el archivo `datasets/uso.md` del repositorio. La matriz de protocolos candidatos está en `datasets/selection.md`. No incluyas en commits datasets restringidos, datos personales ni archivos brutos.
