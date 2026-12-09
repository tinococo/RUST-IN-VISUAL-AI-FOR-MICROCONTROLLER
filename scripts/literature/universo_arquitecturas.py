"""Universo de arquitecturas visuales de los 20 papers frente a los modelos disponibles.

Los datos se extrajeron a mano de los textos completos, citando la tabla, la figura o la sección de
cada paper (columna `evidencia`). Los textos son los PDF de `NEUROYAMS-LAB/literatura/pdf`, el XML de
Europe PMC (#2 y #3) y el autoarchivo de JYX (#4); el #1 no es accesible. El estado de ingeniería
inversa de cada modelo disponible se toma de `results/modelos/inventario-modelos/estado-modelos.csv`.

Escribe:
- results/modelos/universo-arquitecturas/arquitecturas-por-paper.csv: una fila por arquitectura o variante
  evaluada experimentalmente en cada paper, o por paper sin arquitecturas visuales.
- results/modelos/universo-arquitecturas/clasificacion-modelos-locales.csv: los 39 modelos del manifiesto
  (35 TFLite + 4 ONNX) más los artefactos locales no inventariados, clasificados respecto a los papers.

Uso: python -I scripts/literature/universo_arquitecturas.py
"""
import csv
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "results" / "universo-arquitecturas"

# Rol: propuesta | base ejecutada (los autores la midieron) | referencia citada (cifras de terceros o
# perfil analítico) | sin evaluación propia | sin redes neuronales visuales.
# Disponibilidad: local | público no descargado | no publicado | bloqueado | no aplica.
COLUMNAS = ["paper", "arquitectura", "variante", "rol", "tarea", "dataset", "evaluacion", "disponibilidad",
            "modelos_locales", "formato", "repositorio_oficial", "evidencia", "estado_ingenieria_inversa"]
P = [
    # 1 a 5
    ("1", "no identificada", "implementación TinyML básica en Raspberry Pi Pico, ESP32 y Arduino Nano 33 BLE Sense", "propuesta", "visión embebida (sin precisar)", "no accesible", "MCU (según el resumen)", "no publicado", "", "", "", "Solo resumen (OpenAlex). Texto completo inaccesible: MDPI responde HTTP 403"),
    ("2", "MobileNetV1", "96×96 RGB, 2 clases (persona/no persona), transferencia desde ImageNet en Edge Impulse; multiplicador de anchura no indicado", "propuesta", "clasificación binaria de personas", "ImageNet ILSVRC 2017 (4643 persona / 4500 no persona)", "MCU real: ESP32-CAM con TFLM (biblioteca Arduino)", "no publicado", "", "TFLite (TFLM)", "", "Secciones 3.3-3.4 (Edge Impulse, MobileNet v1 a 96×96)"),
    ("2", "YOLOv8", "variante no indicada", "base ejecutada", "detección de objetos en la nube", "imágenes ImageNet capturadas por la ESP32-CAM", "host (portátil con Windows 11); no se ejecuta en el MCU", "público no descargado", "", "PyTorch (Ultralytics)", "", "Sección 3.2 (cloud server con YOLOv8)"),
    ("3", "—", "revisión sistemática de experimentos de terceros", "sin evaluación propia", "", "", "", "no aplica", "", "", "", "Secciones 2-3 (criterios de inclusión de experimentos ajenos)"),
    ("4", "—", "revisión; las cifras de modelos son de trabajos citados", "sin evaluación propia", "", "", "", "no aplica", "", "", "", "Texto completo (autoarchivo JYX)"),
    ("5", "—", "comparación de firmware Rust frente a C", "sin redes neuronales visuales", "", "", "", "no aplica", "", "", "", "Texto completo"),
    # 6 MCUNet
    ("6", "MCUNet (TinyNAS + TinyEngine)", "ImageNet: 10 FPS, 5 FPS, 256kB-1MB (STM32F412), 320kB-1MB (F746), 512kB-2MB (H743)", "propuesta", "clasificación", "ImageNet", "MCU real: STM32F412/F746/F765/H743", "local", "mcunet-in0;mcunet-in1;mcunet-in2;mcunet-in3;mcunet-in4", "TFLite INT8", "https://github.com/mit-han-lab/mcunet", "Tablas 2-4"),
    ("6", "MCUNet (TinyNAS + TinyEngine)", "ImageNet con cuantización int4 o mixta (Tabla 4, >70 % top-1)", "propuesta", "clasificación", "ImageNet", "MCU real", "no publicado", "", "", "https://github.com/mit-han-lab/mcunet", "Tabla 4"),
    ("6", "MCUNet (TinyNAS + TinyEngine)", "VWW: 10 FPS (64×64), 5 FPS (80×80), 320kB-1MB (144×144)", "propuesta", "detección de personas (VWW)", "Visual Wake Words", "MCU real", "local", "mcunet-vww0-oficial;mcunet-vww1-oficial;mcunet-vww2-oficial", "TFLite INT8", "https://github.com/mit-han-lab/mcunet", "Figura 8"),
    ("6", "MCUNet + detector YOLOv2", "224×224, 168 MFLOPs, 1,20 M parámetros", "propuesta", "detección de objetos", "Pascal VOC", "MCU real (H743, 512 kB SRAM)", "no publicado", "", "", "https://github.com/mit-han-lab/mcunet", "Tabla 5 y sección 4.4"),
    ("6", "MobileNetV2 escalada (S-MbV2)", "ImageNet; en el zoo oficial, 0,35× a 144×144", "base ejecutada", "clasificación", "ImageNet", "MCU real (CMSIS-NN y TinyEngine)", "local", "mbv2-w035-r144", "TFLite INT8", "https://github.com/mit-han-lab/mcunet", "Tablas 2-3"),
    ("6", "ProxylessNAS-Mobile escalada (S-Proxyless)", "ImageNet; en el zoo oficial, 0,3× a 176×176", "base ejecutada", "clasificación", "ImageNet", "MCU real", "local", "proxyless-w03-r176", "TFLite INT8", "https://github.com/mit-han-lab/mcunet", "Tabla 2"),
    ("6", "MobileNetV2 y ProxylessNAS escaladas", "puntos de la curva VWW con TF-Lite Micro", "base ejecutada", "detección de personas (VWW)", "Visual Wake Words", "MCU real", "no publicado", "", "", "", "Figura 8"),
    ("6", "MobileNetV2 + YOLOv2 (CMSIS-NN)", "128×128, 34 MFLOPs, 0,87 M parámetros (sin memoria suficiente)", "base ejecutada", "detección de objetos", "Pascal VOC", "MCU real", "no publicado", "", "", "", "Tabla 5"),
    ("6", "SmallCifar, MobileNetV2, ProxylessNAS y MnasNet", "comparación de bibliotecas (TF-Lite Micro, CMSIS-NN, X-Cube-AI, TinyEngine); configuraciones no detalladas en el texto", "base ejecutada", "clasificación", "no indicado", "MCU real", "no publicado", "", "", "", "Figuras 3-4"),
    ("6", "ResNet-18 y MobileNetV2-0.75 (8 bits)", "comparación de memoria y exactitud", "referencia citada", "clasificación", "ImageNet", "no se ejecutan en MCU", "no aplica", "", "", "", "Figura 7 y Tabla 4"),
    # 7 MicroFlow
    ("7", "MobileNetV1-0.25 (person detection de TFLM)", "96×96×1, 2 clases, 30 capas, 301 kB", "base ejecutada", "detección de personas (VWW)", "Visual Wake Words (406 muestras de prueba)", "MCU real: MicroFlow frente a TFLM", "local", "person_detect (control MobileNet V1)", "TFLite INT8", "https://github.com/tensorflow/tflite-micro", "Tabla 3 y sección 6.1"),
    # 8 MicroNets
    ("8", "MicroNet-VWW (DNAS)", "VWW-2 (50×50×1), VWW-3 (128×128×1), VWW-4 (128×128×1)", "propuesta", "detección de personas (VWW)", "Visual Wake Words", "MCU real: STM32F446RE, F746ZG, F767ZI", "local", "micronets-vww2-oficial;micronets-vww3-oficial;micronets-vww4-oficial", "TFLite INT8", "https://github.com/ARM-software/ML-zoo", "Tabla 4 y Figura 6"),
    ("8", "MicroNet-VWW (DNAS)", "VWW-1 (88,03 %)", "propuesta", "detección de personas (VWW)", "Visual Wake Words", "MCU real", "no publicado", "", "", "https://github.com/ARM-software/ML-zoo", "Tabla 4"),
    ("8", "MobileNetV2 (MBNETV2-M, MBNETV2-S), ProxylessNAS y MBNetV2-0.5", "trabajo previo medido en la tabla de resultados", "base ejecutada", "detección de personas (VWW)", "Visual Wake Words", "MCU real (latencias reportadas)", "no publicado", "", "", "", "Tabla 4"),
    ("8", "MobileNetV1-0.25 (person detection de TFLM)", "trabajo previo", "base ejecutada", "detección de personas (VWW)", "Visual Wake Words", "MCU real", "local", "person_detect (control MobileNet V1)", "TFLite INT8", "https://github.com/tensorflow/tflite-micro", "Tabla 4"),
    ("9", "—", "estado de Rust en sistemas embebidos", "sin redes neuronales visuales", "", "", "", "no aplica", "", "", "", "Texto completo"),
    # 10 Ariel-ML
    ("10", "LeNet-5", "float y cuantizada; la única con mediciones publicadas", "base ejecutada", "clasificación de dígitos manuscritos", "MNIST (implícito: reconocimiento de dígitos)", "MCU real (Ariel OS, Rust)", "público no descargado", "", "MLIR compilado (compiled_models/lenet5_*.mlir)", "https://github.com/ariel-os/Ariel-ML", "Tablas 1-3; el repositorio también contiene mcunet_10fps_vww.mlir, sin mediciones en el paper"),
    # 11 TFLM
    ("11", "MobileNetV1-0.25 (person detection de TFLM)", "modelo VWW de Chowdhery et al. (2019)", "base ejecutada", "detección de personas (VWW)", "Visual Wake Words", "MCU real (Sparkfun Edge y otras plataformas)", "local", "person_detect (control MobileNet V1)", "TFLite INT8", "https://github.com/tensorflow/tflite-micro", "Tablas 1-3"),
    ("11", "modelo convolucional de referencia", "sin especificar en el texto", "base ejecutada", "no indicada", "no indicado", "MCU real", "no publicado", "", "", "", "Tabla 3"),
    # 12 EtinyNet
    ("12", "EtinyNet", "EtinyNet-1.0 (66,5 % top-1, backbone de 477 K parámetros), EtinyNet-0.75 y EtinyNet-0.5", "propuesta", "clasificación", "ImageNet-1000", "ASIC NCP + MCU", "público no descargado", "", "MXNet Gluon (.params, 3,2 MB)", "https://github.com/aztc/EtinyNet (no citado en el #12; sin licencia; pesos 0.6662_imagenet_etinynet_477k)", "Sección III, Tabla II y Figura 3"),
    ("12", "MobileNetV2, MobileNeXt, ShuffleNetV2 y serie MCUNet", "comparación de exactitud", "referencia citada", "clasificación", "ImageNet", "cifras de terceros", "no aplica", "", "", "", "Tabla II"),
    ("12", "detector basado en EtinyNet", "demostración a 30 FPS; arquitectura del detector no detallada", "propuesta", "detección y reconocimiento de objetos", "no indicado", "sistema NCP", "no publicado", "", "", "", "Resumen y sección VI"),
    ("13", "—", "comparación de C, Rust, Python y Lua en ESP8266", "sin redes neuronales visuales", "", "", "", "no aplica", "", "", "", "Resumen (OpenAlex); texto no accesible"),
    # 14 TinyissimoYOLO
    ("14", "TinyissimoYOLO (original)", "18 configuraciones TY:clases-kernel-entrada, con clases {3, 10, 20}, kernel de la 1.ª capa {3, 7} y entrada {88, 112, 224}; la Tabla 1 reporta el mAP de 15", "propuesta", "detección de objetos", "Pascal VOC (completo y subconjuntos de 3 y 10 clases)", "MCU real: GAP9 (NE16), MAX78000, Apollo4b, STM32L4R9, STM32H7A3", "no publicado", "", "QuantLab (PyTorch) / NNTool", "https://github.com/ETH-PBL/TinyissimoYOLO", "Tablas 1-3"),
    ("14", "YOLOv1", "20-7-7×7-448", "base ejecutada", "detección de objetos", "Pascal VOC", "entrenamiento y evaluación (no en MCU)", "no publicado", "", "", "", "Tabla 1"),
    # 15 MCUBench
    ("15", "Detectores YOLO con cabeza YOLOv8", "familias YOLOv3/v4/v5/v6s-3/v7/v8 × profundidad × anchura (0,05-0,25) × ReLU/SiLU × entrada (128-224); más de 100 modelos y frentes de Pareto en 7 MCU", "propuesta", "detección de objetos", "Pascal VOC (y ajuste fino)", "MCU real: 7 placas STM32", "bloqueado", "", "PyTorch / TFLite", "https://github.com/Deeplite/deeplite-torch-zoo (eliminado)", "Tablas 1, 3-5"),
    # 16 MCUNetV2
    ("16", "MCUNetV2", "M4 (ImageNet, F412, 119 M MAC, 64,9 %) y H7 (ImageNet, H743)", "propuesta", "clasificación", "ImageNet", "MCU real", "no publicado", "", "", "https://github.com/mit-han-lab/mcunet", "Tabla 2"),
    ("16", "MCUNetV2", "variante ImageNet a 224×224 con SE del repositorio TinyEngine («for testing purpose»); no es M4 (Flash) ni reproduce H7 a 224 (216,8 M frente a 256 M MAC): correspondencia no determinada", "propuesta", "clasificación", "ImageNet", "MCU real (TinyEngine)", "local", "tinyengine-mcunetv2-large", "TFLite (interfaz FLOAT32)", "https://github.com/mit-han-lab/tinyengine", "Tabla 2 y manifiesto"),
    ("16", "MCUNetV2 + detector", "H7 (0,67 M parámetros, 343 M MAC, 68,3 % mAP) y M4 (0,47 M, 172 M MAC, 64,6 %)", "propuesta", "detección de objetos", "Pascal VOC", "MCU real", "no publicado", "", "", "https://github.com/mit-han-lab/mcunet", "Tabla 3"),
    ("16", "MCUNetV2-L", "detección de caras, 1,10 G MAC (y MCUNetV2-S, 0,11 G MAC, en la misma tabla)", "propuesta", "detección de caras", "WIDER FACE", "perfil analítico (640×480)", "no publicado", "", "", "", "Tabla 4"),
    ("16", "MCUNetV2 (VWW)", "puntos de la curva exactitud-SRAM", "propuesta", "detección de personas (VWW)", "Visual Wake Words", "MCU real", "no publicado", "", "", "", "Figuras 7 y 9"),
    ("16", "MobileNetV2 redistribuida (MbV2-RD)", "inferencia por parches", "propuesta", "clasificación", "ImageNet", "analítica y MCU real", "no publicado", "", "", "", "Tabla 1 y Figura 4"),
    ("16", "MobileNetV2 0,35× (r=144) y ProxylessNAS 0,3× (r=176)", "bases con TinyEngine", "base ejecutada", "clasificación", "ImageNet", "MCU real", "local", "mbv2-w035-r144;proxyless-w03-r176", "TFLite INT8", "https://github.com/mit-han-lab/mcunet", "Tabla 2"),
    ("16", "MobileNetV2, FBNet-A, OFA-CPU y MnasNet", "perfil de memoria con y sin parches", "referencia citada", "clasificación", "ImageNet", "analítica", "no aplica", "", "", "", "Figura 5"),
    ("16", "EXTD, LFFD, RNNPool-Face-C y EagleEye", "bases de detección de caras", "referencia citada", "detección de caras", "WIDER FACE", "analítica (cifras de terceros)", "no aplica", "", "", "", "Tabla 4"),
    # 17 MCU-MixQ
    ("17", "VGG-Tiny y MobileNet-Tiny", "precisión mixta de 2 a 8 bits; comparadas con CMix-NN, WPC&DDD y TinyEngine (8 bits)", "propuesta", "clasificación y detección de personas", "CIFAR-10 y Visual Wake Words", "MCU real: STM32F746 a 216 MHz", "no publicado", "", "", "https://anonymous.4open.science/r/MCU-MixQ-FCD7 (anónimo, no estable); su API redirige (302) a https://github.com/blacknickwield/MCU-MixQ@88dfff9d, sin licencia: MixQTinyVGG no coincide con la Tabla I y MobileNet-Tiny no está", "Tabla I y sección V"),
    # 18 Wake Vision
    ("18", "MobileNetV2-0.25", "160×160 por defecto; barridos de entrada (64-256) y de anchura; profesor MobileNetV2-1.0 para destilación", "propuesta", "detección de personas", "Wake Vision y VWW", "entrenamiento y evaluación de exactitud (no en MCU)", "local", "mobilenetv2-wv", "TFLite UINT8", "https://github.com/harvard-edge/Wake_Vision", "Tablas 2 y 5, sección 5"),
    ("19", "—", "algoritmos clásicos (FFT, CRC, SHA, IIR, FIR) en C/C++, MicroPython, Rust y TinyGo", "sin redes neuronales visuales", "", "", "", "no aplica", "", "", "", "Resumen (OpenAlex); MDPI HTTP 403"),
    # 20 Nano-U
    ("20", "Nano-U", "3357 parámetros, INT8, entrada 60×80", "propuesta", "segmentación binaria de terreno", "Botanic Garden y TinyAgri", "MCU real: ESP32-S3 con MicroFlow (Rust)", "local", "nanou-botanicgarden;nanou-tinyagri", "TFLite INT8", "https://github.com/federico-pizz/Nano-U", "Tablas II-IV"),
    ("20", "BU-Net (U-Net profesor)", "12,85 M parámetros, canales 64-1024", "base ejecutada", "segmentación binaria de terreno", "Botanic Garden y TinyAgri", "host (entrenamiento y destilación)", "no publicado", "", "", "https://github.com/federico-pizz/Nano-U", "Sección III-A y Tablas II-III"),
    ("20", "MobileNetV1-0.25 (person detection de TFLM)", "210 708 parámetros (coincide con person_detect.tflite)", "base ejecutada", "clasificación binaria", "Visual Wake Words", "MCU real: ESP32-S3-CAM", "local", "person_detect (control MobileNet V1)", "TFLite INT8", "https://github.com/tensorflow/tflite-micro", "Tabla IV"),
]

# Clasificación de los modelos del manifiesto y de los artefactos locales sin inventariar.
# directa: el artefacto es la variante evaluada en el paper. familia: misma arquitectura, otra
# configuración o correspondencia sin verificar. redundante: misma arquitectura que un modelo directo,
# reentrenada o reexportada. auxiliar: no aparece en ninguno de los 20 papers.
C = {
    "mcunet-in0": ("directa", "6", "MCUNet ImageNet 10 FPS"), "mcunet-in1": ("directa", "6", "MCUNet ImageNet 5 FPS"),
    "mcunet-in2": ("directa", "6", "MCUNet ImageNet 256kB-1MB"), "mcunet-in3": ("directa", "6", "MCUNet ImageNet 320kB-1MB"),
    "mcunet-in4": ("directa", "6", "MCUNet ImageNet 512kB-2MB"),
    "mcunet-vww0-oficial": ("directa", "6", "MCUNet VWW 10 FPS"), "mcunet-vww1-oficial": ("directa", "6", "MCUNet VWW 5 FPS"),
    "mcunet-vww2-oficial": ("directa", "6", "MCUNet VWW 320kB-1MB"),
    "mbv2-w035-r144": ("directa", "6;16", "base S-MbV2 (Tabla 2 de MCUNetV2)"), "proxyless-w03-r176": ("directa", "6;16", "base S-Proxyless (Tabla 2 de MCUNetV2)"),
    "micronets-vww2-oficial": ("directa", "8", "MicroNet-VWW-2"), "micronets-vww3-oficial": ("directa", "8", "MicroNet-VWW-3"),
    "micronets-vww4-oficial": ("directa", "8", "MicroNet-VWW-4"),
    "nanou-botanicgarden": ("directa", "20", "Nano-U INT8 (Botanic Garden)"), "nanou-tinyagri": ("directa", "20", "Nano-U INT8 (TinyAgri)"),
    "tinyissimo-v1": ("familia", "14", "TinyissimoYOLO original del repositorio a 128×128 con pesos aleatorios; ninguna de las 18 configuraciones TY del paper"),
    "mobilenetv2-wv": ("familia", "18", "MobileNetV2 de 235 346 parámetros a 224×224: compatible con 0,25× (inferido por parámetros y MAC), dentro del barrido de resolución del paper"),
    "tinyengine-mcunetv2-large": ("familia", "16", "MCUNetV2 ImageNet 224×224 (1,80 M parámetros, 216,8 M MAC); no coincide con una fila verificada de la Tabla 2"),
    "mcunet-10fps-vww": ("redundante", "6", "MCUNet VWW 10 FPS reentrenada con Wake Vision (UINT8)"),
    "mcunet-5fps-vww": ("redundante", "6", "MCUNet VWW 5 FPS reentrenada con Wake Vision (UINT8)"),
    "mcunet-320kb-1mb-vww": ("redundante", "6", "MCUNet VWW 320kB-1MB reentrenada con Wake Vision (UINT8)"),
    "micronets-vww2-50": ("redundante", "8", "MicroNet-VWW-2 reentrenada con Wake Vision (UINT8)"),
    "micronets-vww3-128": ("redundante", "8", "MicroNet-VWW-3 reentrenada con Wake Vision (UINT8)"),
    "micronets-vww4-128": ("redundante", "8", "MicroNet-VWW-4 reentrenada con Wake Vision (UINT8)"),
    "tinyengine-vww": ("redundante", "6", "misma arquitectura que mcunet-5fps_vww, exportada con interfaz FLOAT32"),
    "colabnas-k2-c3": ("auxiliar", "", "ColabNAS (zoo de Wake Vision); no aparece en los 20 papers"),
    "colabnas-k4-c5": ("auxiliar", "", "ColabNAS (zoo de Wake Vision)"), "colabnas-k8-c5": ("auxiliar", "", "ColabNAS (zoo de Wake Vision)"),
    "wv-anas-benalla": ("auxiliar", "", "modelo de la comunidad Wake Vision"), "wv-apighetti": ("auxiliar", "", "modelo de la comunidad Wake Vision"),
    "wv-benx13": ("auxiliar", "", "modelo de la comunidad Wake Vision"), "wv-cezar": ("auxiliar", "", "modelo de la comunidad Wake Vision"),
    "wv-mohammad-hallaq": ("auxiliar", "", "modelo de la comunidad Wake Vision"), "wv-samy": ("auxiliar", "", "modelo de la comunidad Wake Vision"),
    "wv-ymac": ("auxiliar", "", "modelo de la comunidad Wake Vision"),
    "tinyengine-detection": ("auxiliar", "", "detector de personas de TinyEngine (cabeza Yolo3Output, 1 clase, 128×160); no es el detector VOC de MCUNet ni de MCUNetV2"),
    "tinyissimo-v1-small": ("auxiliar", "", "variante del repositorio no evaluada en el #14"),
    "tinyissimo-v5": ("auxiliar", "", "variante del repositorio no evaluada en el #14"),
    "tinyissimo-v8": ("auxiliar", "15", "variante del repositorio no evaluada en el #14; su cabeza (C2f + DFL, estilo YOLOv8) es la que usa MCUBench (#15), así que sirve de sustituto de esa familia"),
    "mcubench": ("bloqueado", "15", "más de 100 detectores YOLO; repositorio eliminado"),
    "styolo-stresnet": ("auxiliar", "", "STYOLO/STResNet (arXiv:2601.05364) no está entre los 20 papers; pesos bloqueados por SLA0044"),
}
EXTRA = [  # artefactos locales usados por los papers pero ausentes del manifiesto
    dict(nombre="person_detect (control MobileNet V1)", clase="directa (control fuera del manifiesto)", papers="7;8;11;20",
         detalle="MobileNetV1-0.25 de TFLM, 96×96×1: 207 968 pesos INT8 + 2 740 valores INT32 (2 738 sesgos y un tensor de forma) = 210 708, la cifra de la Tabla IV de Nano-U; 300 568 B; git hash-object 8159d01e5b5971605fbd2d8a22d16a74b4ec178b, el esperado en mobilenet-v1.md; TF 2.15 lo rechaza (quantized_dimension=3 en tensores 1-D)",
         formato="TFLite INT8", ruta=".vision-data/person_detect.tflite (idéntico a tflite-micro@c30ea54c tensorflow/lite/micro/models/person_detect.tflite)",
         estado_ingenieria_inversa="estructura y MAC por capa en mobilenet-v1.md; fallo numérico registrado sin corregir (HANDOFF)"),
]
ESTADO = ["arquitectura", "matematica", "grafo", "memoria_simulada", "validacion_rust", "latencia", "memoria_real",
          "kernels", "ensamblador", "exactitud", "esp32s3"]


ABREV = {"validado": "V", "parcial": "P", "pendiente": "–", "bloqueado": "B", "no aplicable": "n/a"}
ETAPAS = [("arquitectura", "arq"), ("matematica", "mat"), ("grafo", "grafo"), ("memoria_simulada", "mem.sim"),
          ("validacion_rust", "Rust"), ("latencia", "lat"), ("kernels", "kern"), ("ensamblador", "asm")]


# Arquitecturas sin modelo local reconstruidas analíticamente desde el código o las figuras oficiales (PR #57).
ANALITICO = {
    ("12", "EtinyNet"): "reconstrucción analítica desde etinynet.py (PR #57): 0,98 M = README; el checkpoint publicado "
                        "es un detector SSD con backbone EtinyNet-1.0 (formas leídas, pesos no redistribuidos); 477 K no reproducido",
    ("14", "TinyissimoYOLO (original)"): "reconstrucción analítica desde la Figura 1 (PR #57): parámetros 14/18 exactos "
                                         "(4 con +17 280 sin explicar); MAC coherentes con ciclos × MAC/ciclo publicados",
    ("20", "BU-Net (U-Net profesor)"): "reconstrucción analítica desde create_bu_net (PR #57): 12 850 472 = 12,85 M "
                                       "(recuento de Keras con estadísticas de BN)",
    # Reconstrucción del 2026-12-06 (reconstruccion-arquitecturas-directas.md, §7)
    ("2", "MobileNetV1"): "α no determinado: candidatos de Edge Impulse a 96×96 α ∈ {0,1; 0,2; 0,25} (36 835, 136 141 y "
                          "210 850 parámetros TFLite; 1,45, 4,87 y 7,49 M MAC); el paper no publica tamaño, RAM ni α",
    ("6", "MCUNet + detector YOLOv2"): "backbone no publicado; ningún backbone del zoo + 1×1→125 da 1,20 M / 168 M; "
                                       "«FLOPs» = MAC (#16 Tabla 3 repite 168 M como MACs)",
    ("6", "MobileNetV2 + YOLOv2 (CMSIS-NN)"): "anchura y cabeza no publicadas; MbV2 w=0,5 r=128 (última 1280) + 1×1→125: "
                                              "0,848 M (0,866 M con estadísticas BN) y 33,86 M MAC; no determinado",
    ("16", "MCUNetV2"): "sin configuración publicada; tinyengine-mcunetv2-large no es M4 (Flash) ni reproduce H7 a 224 "
                        "(216,8 M frente a 256 M MAC)",
    ("16", "MCUNetV2 + detector"): "sin configuración publicada; tinyengine-detection (0,16 M, 18,3 M MAC, 128×160) "
                                   "no corresponde a M4 ni a H7",
    ("16", "MCUNetV2-L"): "sin configuración publicada (ni L ni S): no determinado",
    ("16", "MCUNetV2 (VWW)"): "Figura 9: stem y 13 bloques MB a 160×160 sin anchuras; parámetros y MAC no determinados",
}


def estado_fila(fila, estado):
    """Resume el estado de ingeniería inversa del primer modelo local de la fila."""
    locales = [m for m in fila[8].split(";") if m]
    if not locales:
        if (fila[0], fila[1]) in ANALITICO:
            return ANALITICO[(fila[0], fila[1])]
        return "sin artefacto" if fila[7] not in ("no aplica",) else ""
    e = estado.get(locales[0])
    if e is None:
        extra = {x["nombre"]: x for x in EXTRA}.get(locales[0])
        return extra["estado_ingenieria_inversa"] if extra else "sin analizar (fuera del inventario)"
    return " ".join(f"{c}:{ABREV.get(e.get(k, ''), '?')}" for k, c in ETAPAS if e.get(k))


def escribir_tabla_md(filas):
    """Sustituye la tabla entre marcadores en la página de documentación."""
    pagina = RAIZ / "docs/model-analysis/universo-arquitecturas.md"
    if not pagina.exists():
        return
    lineas = ["| # | Arquitectura | Variante | Rol | Tarea | Disponibilidad | Formato | Repositorio oficial | Estado de ingeniería inversa |",
              "|---|---|---|---|---|---|---|---|---|"]
    for f in filas:
        if f[3] in ("sin evaluación propia", "sin redes neuronales visuales"):
            continue
        celdas = [f[0], f[1], f[2], f[3], f[4], f[7] + (f" ({f[8].replace(';', ', ')})" if f[8] else ""), f[9], f[10], f[12]]
        lineas.append("| " + " | ".join(c.replace("|", "/") for c in celdas) + " |")
    texto = pagina.read_text(encoding="utf-8")
    ini, fin = "<!-- tabla-por-paper:inicio -->", "<!-- tabla-por-paper:fin -->"
    a, b = texto.index(ini) + len(ini), texto.index(fin)
    salto = chr(10)
    pagina.write_text(texto[:a] + salto + salto.join(lineas) + salto + texto[b:], encoding="utf-8")


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    manifiesto = {r["nombre"]: r for r in csv.DictReader(open(RAIZ / "results/modelos/inventario-modelos/manifiesto.csv", encoding="utf-8"))}
    estado = {r["modelo"]: r for r in csv.DictReader(open(RAIZ / "results/modelos/inventario-modelos/estado-modelos.csv", encoding="utf-8"))}
    filas_p = [list(f) + [estado_fila(f, estado)] for f in P]
    with open(SALIDA / "arquitecturas-por-paper.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNAS)
        w.writerows(filas_p)
    escribir_tabla_md(filas_p)
    faltan = set(manifiesto) ^ set(C)
    assert not faltan, f"clasificación incompleta: {sorted(faltan)}"
    campos = ["nombre", "clase", "papers", "detalle", "formato", "ruta", "estado_ingenieria_inversa"]
    filas = []
    for n, (clase, papers, detalle) in C.items():
        m, e = manifiesto[n], estado.get(n, {})
        resumen = "; ".join(f"{c}={e[c]}" for c in ESTADO if e.get(c))
        filas.append(dict(nombre=n, clase=clase, papers=papers, detalle=detalle,
                          formato=f"{m['formato']} {m['precision_interfaz']}".strip(), ruta=m["ruta"],
                          estado_ingenieria_inversa=resumen))
    filas += EXTRA
    with open(SALIDA / "clasificacion-modelos-locales.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    import collections
    print("arquitecturas por paper:", len(P), "filas")
    print("modelos clasificados:", collections.Counter(f["clase"] for f in filas))


if __name__ == "__main__":
    main()
