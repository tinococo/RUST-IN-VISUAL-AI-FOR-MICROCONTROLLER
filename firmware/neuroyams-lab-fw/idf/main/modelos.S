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

    .balign 16
    .global ny_ck2c3_modelo
ny_ck2c3_modelo:
    .incbin NY_RUTA_CK2C3_MODELO
    .global ny_ck2c3_modelo_fin
ny_ck2c3_modelo_fin:

    .balign 16
    .global ny_ck4c5_modelo
ny_ck4c5_modelo:
    .incbin NY_RUTA_CK4C5_MODELO
    .global ny_ck4c5_modelo_fin
ny_ck4c5_modelo_fin:

    .balign 16
    .global ny_ck8c5_modelo
ny_ck8c5_modelo:
    .incbin NY_RUTA_CK8C5_MODELO
    .global ny_ck8c5_modelo_fin
ny_ck8c5_modelo_fin:

    .balign 16
    .global ny_wvanas_modelo
ny_wvanas_modelo:
    .incbin NY_RUTA_WVANAS_MODELO
    .global ny_wvanas_modelo_fin
ny_wvanas_modelo_fin:

    .balign 16
    .global ny_wvapi_modelo
ny_wvapi_modelo:
    .incbin NY_RUTA_WVAPI_MODELO
    .global ny_wvapi_modelo_fin
ny_wvapi_modelo_fin:

    .balign 16
    .global ny_wvben_modelo
ny_wvben_modelo:
    .incbin NY_RUTA_WVBEN_MODELO
    .global ny_wvben_modelo_fin
ny_wvben_modelo_fin:

    .balign 16
    .global ny_wvhal_modelo
ny_wvhal_modelo:
    .incbin NY_RUTA_WVHAL_MODELO
    .global ny_wvhal_modelo_fin
ny_wvhal_modelo_fin:

    .balign 16
    .global ny_wvsamy_modelo
ny_wvsamy_modelo:
    .incbin NY_RUTA_WVSAMY_MODELO
    .global ny_wvsamy_modelo_fin
ny_wvsamy_modelo_fin:

    .balign 16
    .global ny_wvymac_modelo
ny_wvymac_modelo:
    .incbin NY_RUTA_WVYMAC_MODELO
    .global ny_wvymac_modelo_fin
ny_wvymac_modelo_fin:

    .balign 16
    .global ny_nuta_modelo
ny_nuta_modelo:
    .incbin NY_RUTA_NUTA_MODELO
    .global ny_nuta_modelo_fin
ny_nuta_modelo_fin:

    .balign 16
    .global ny_nubg_modelo
ny_nubg_modelo:
    .incbin NY_RUTA_NUBG_MODELO
    .global ny_nubg_modelo_fin
ny_nubg_modelo_fin:
