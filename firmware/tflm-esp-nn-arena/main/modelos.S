/* Modelos .tflite y fixtures embebidos desde su ruta original (no se copian
 * al repositorio). Cada bloque se alinea a 16 B: TFLM lee escalares y
 * ESP-NN carga vectores directamente desde el flatbuffer en flash.
 * Las rutas llegan como macros desde main/CMakeLists.txt. */

    .section .rodata.ny_datos, "a"

    .balign 16
    .global ny_in0_modelo
ny_in0_modelo:
    .incbin NY_RUTA_IN0_MODELO
    .global ny_in0_modelo_fin
ny_in0_modelo_fin:

    .balign 16
    .global ny_in0_entrada
ny_in0_entrada:
    .incbin NY_RUTA_IN0_ENTRADA
    .global ny_in0_entrada_fin
ny_in0_entrada_fin:

    .balign 16
    .global ny_in0_salida
ny_in0_salida:
    .incbin NY_RUTA_IN0_SALIDA
    .global ny_in0_salida_fin
ny_in0_salida_fin:

    .balign 16
    .global ny_vww2_modelo
ny_vww2_modelo:
    .incbin NY_RUTA_VWW2_MODELO
    .global ny_vww2_modelo_fin
ny_vww2_modelo_fin:

    .balign 16
    .global ny_vww2_entrada
ny_vww2_entrada:
    .incbin NY_RUTA_VWW2_ENTRADA
    .global ny_vww2_entrada_fin
ny_vww2_entrada_fin:

    .balign 16
    .global ny_vww2_salida
ny_vww2_salida:
    .incbin NY_RUTA_VWW2_SALIDA
    .global ny_vww2_salida_fin
ny_vww2_salida_fin:

    .balign 16
    .global ny_pd_modelo
ny_pd_modelo:
    .incbin NY_RUTA_PD_MODELO
    .global ny_pd_modelo_fin
ny_pd_modelo_fin:

    .balign 16
    .global ny_pd_entrada
ny_pd_entrada:
    .incbin NY_RUTA_PD_ENTRADA
    .global ny_pd_entrada_fin
ny_pd_entrada_fin:

    .balign 16
    .global ny_pd_salida
ny_pd_salida:
    .incbin NY_RUTA_PD_SALIDA
    .global ny_pd_salida_fin
ny_pd_salida_fin:
