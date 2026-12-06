/* Modelos .tflite embebidos desde su ruta original (no se copian al repositorio), como en
 * firmware/tflm-esp-nn-arena de 1chan. Cada modelo se alinea a 16 B: TFLM lee escalares y
 * ESP-NN carga vectores directamente desde el flatbuffer en flash. Las rutas llegan como
 * macros desde main/CMakeLists.txt. El SHA-256 se calcula en el dispositivo al arrancar. */

    .section .rodata.ny_modelos, "a"

    .balign 16
    .global ny_in0_modelo
ny_in0_modelo:
    .incbin NY_RUTA_IN0_MODELO
    .global ny_in0_modelo_fin
ny_in0_modelo_fin:

    .balign 16
    .global ny_vww2_modelo
ny_vww2_modelo:
    .incbin NY_RUTA_VWW2_MODELO
    .global ny_vww2_modelo_fin
ny_vww2_modelo_fin:

    .balign 16
    .global ny_pd_modelo
ny_pd_modelo:
    .incbin NY_RUTA_PD_MODELO
    .global ny_pd_modelo_fin
ny_pd_modelo_fin:
