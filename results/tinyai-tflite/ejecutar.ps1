# Reproduce el análisis de todos los modelos TFLite locales desde la raíz de investigación.
# Requiere ../.tflite-venv (TensorFlow 2.15.1) y los repositorios de ../upstream en los
# commits registrados en results/tinyai-tflite/procedencia.csv.
$ErrorActionPreference = 'Stop'
$py = '../.tflite-venv/Scripts/python.exe'
$W = '../upstream/Wake_Vision/model_zoo'
$T = '../upstream/tinyengine/assets'
$N = '../upstream/Nano-U/models'
$M = '../upstream/mcunet-release'      # descargas oficiales de hanlab18.mit.edu (procedencia.csv)
$Z = '../upstream/mlzoo-micronets'     # objetos LFS de ARM-software/ML-zoo@fec0bb5 (procedencia.csv)
$modelos = @(
    "colabnas-k2-c3=$W/wv_quality_k_2_c_3.tflite", "colabnas-k4-c5=$W/wv_quality_k_4_c_5.tflite",
    "colabnas-k8-c5=$W/wv_quality_k_8_c_5.tflite",
    "mcunet-10fps-vww=$W/wv_quality_mcunet-10fps_vww.tflite", "mcunet-5fps-vww=$W/wv_quality_mcunet-5fps_vww.tflite",
    "mcunet-320kb-1mb-vww=$W/wv_quality_mcunet-320kb-1mb_vww.tflite",
    "micronets-vww2-50=$W/wv_quality_micronets_vww2_50_50_INT8.tflite",
    "micronets-vww3-128=$W/wv_quality_micronets_vww3_128_128_INT8.tflite",
    "micronets-vww4-128=$W/wv_quality_micronets_vww4_128_128_INT8.tflite",
    "mobilenetv2-wv=$W/wv_quality_mobilenetv2.tflite",
    "wv-anas-benalla=$W/wv_quality_anas_benalla.tflite", "wv-apighetti=$W/wv_quality_apighetti.tflite",
    "wv-benx13=$W/wv_quality_benx13.tflite", "wv-cezar=$W/wv_quality_cezar.tflite",
    "wv-mohammad-hallaq=$W/wv_quality_mohammad_hallaq.tflite", "wv-samy=$W/wv_quality_samy.tflite",
    "wv-ymac=$W/wv_quality_ymac.tflite",
    "tinyengine-vww=$T/vww.tflite", "tinyengine-mcunetv2-large=$T/mcunetv2_large.tflite",
    "tinyengine-detection=$T/detection.tflite",
    "nanou-botanicgarden=$N/BotanicGarden/nanou.tflite", "nanou-tinyagri=$N/TinyAgri/nanou.tflite",
    "mcunet-in0=$M/mcunet-10fps_imagenet.tflite", "mcunet-in1=$M/mcunet-5fps_imagenet.tflite",
    "mcunet-in2=$M/mcunet-256kb-1mb_imagenet.tflite", "mcunet-in3=$M/mcunet-320kb-1mb_imagenet.tflite",
    "mcunet-in4=$M/mcunet-512kb-2mb_imagenet.tflite", "mbv2-w035-r144=$M/mbv2-w0.35-r144_imagenet.tflite",
    "proxyless-w03-r176=$M/proxyless-w0.3-r176_imagenet.tflite", "mcunet-vww0-oficial=$M/mcunet-10fps_vww.tflite",
    "mcunet-vww1-oficial=$M/mcunet-5fps_vww.tflite", "mcunet-vww2-oficial=$M/mcunet-320kb-1mb_vww.tflite",
    "micronets-vww2-oficial=$Z/vww2_50_50_INT8.tflite", "micronets-vww3-oficial=$Z/vww3_128_128_INT8.tflite",
    "micronets-vww4-oficial=$Z/vww4_128_128_INT8.tflite"
)
& $py -I scripts/vision/analizar_tflite.py --salida results/tinyai-tflite @modelos 2>&1 |
    Where-Object { $_ -notmatch 'oneDNN|cpu_feature|rebuild TensorFlow|INFO: Created|^WARNING' } |
    Tee-Object -FilePath results/tinyai-tflite/ejecucion.txt
