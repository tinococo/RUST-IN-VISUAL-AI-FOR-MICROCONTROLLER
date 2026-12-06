# Procedencia de los archivos de etiquetas

Descargados o transcritos el 2026-12-06. Las sumas SHA-256 corresponden a los archivos de esta carpeta.

| Archivo | Contenido | Origen | Licencia | SHA-256 |
|---|---|---|---|---|
| `imagenet1k_wnids.txt` | 1000 wnids de ILSVRC, uno por línea, en orden lexicográfico | Copia literal de `research/slim/datasets/imagenet_lsvrc_2015_synsets.txt` de `tensorflow/models`, commit `bdd08ddf6f23b0ee43f18dc3c531b0ca3daff9cd` (`https://raw.githubusercontent.com/tensorflow/models/bdd08ddf6f23b0ee43f18dc3c531b0ca3daff9cd/research/slim/datasets/imagenet_lsvrc_2015_synsets.txt`) | Apache-2.0: el `LICENSE` del repositorio cubre la carpeta `/research` | `70002b0ff5de60a3a17a82dbfcff291931f96225ddf941ad2e182fc39e183d15` |
| `imagenet1k_etiquetas.tsv` | `índice<TAB>wnid<TAB>nombre`; índices 0–999 | Derivado: el orden es el de `imagenet1k_wnids.txt` y los nombres salen de `research/slim/datasets/imagenet_metadata.txt` del mismo commit (sha256 del original `5b8db22d2e2b0ad28b55c9c502eb45e018bc0c907524b8782958cca4805689ea`). Se generó con `awk`, uniendo por wnid; no falta ningún wnid | Apache-2.0 (obra derivada; se conserva la atribución a los autores de TensorFlow) | `0d0a9b5a9bc4bfe52fd0f6f8d011be77b3a8d551e3ec6d8dbb0ccaef7faeb1ce` |
| `micronet_vww_etiquetas.txt` | `Not Person`, `Person` (índices 0 y 1) | Transcrito de `models/visual_wake_words/micronet_vww2/tflite_int8/get_class_labels.sh:19-21` de `ARM-software/ML-zoo`, commit `fec0bb5bcd486eb2839cdb7d437d466067402a6a` | Apache-2.0 (cabecera SPDX del script) | `cb7425a772283e37b93655f961a9fb3cef3a2ceb401e6c778e3e2872f4f1c411` |
| `person_detect_etiquetas.txt` | `notperson`, `person` (índices 0 y 1) | Transcrito de `tensorflow/lite/micro/examples/person_detection/model_settings.cc:18-21` de `tensorflow/tflite-micro`, commit `c30ea54c20a5ca2c0ac5d43280c61ceef78e7fb0` | Apache-2.0 | `ce1576ade1c72da1ba14073901d67cd63e53a91a797516f1720817060edc1c25` |

## Notas

- **Orden de ImageNet en MCUNet.** `eval_tflite.py` de MCUNet usa `torchvision.datasets.ImageFolder`, que ordena las carpetas de clase con `sorted()`. Si las carpetas de `val` se llaman por wnid, que es la convención estándar aunque el repositorio no lo diga, el índice *i* de la salida es el *i*-ésimo wnid de `imagenet1k_wnids.txt`. El modelo tiene 1000 salidas, así que no hay clase de fondo: a diferencia de slim, que usa 1001 clases, no hay desplazamiento de +1.
- **Nombre repetido.** En `imagenet1k_etiquetas.tsv`, `crane` aparece dos veces: el ave (`n02012849`) y la máquina (`n03126707`). Identifica las clases por índice o por wnid, no por nombre.
- **Mismo conjunto de clases.** El archivo se llama `lsvrc_2015`, pero slim lo usa para ILSVRC 2012: `research/slim/datasets/imagenet.py:15` y `:90-96` comprueban que contiene 1000 synsets. La clasificación de ILSVRC mantuvo el mismo conjunto de 1000 clases entre 2012 y 2017; esto es conocimiento general, no se ha verificado aquí archivo por archivo.
