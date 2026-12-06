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

#if NY_F1
/* Lotes de F1 (protocolo del PR #71), preparados fuera del repositorio con
 * herramientas/preparar_lotes.py. */
    .balign 16
    .global ny_in0_lote_ent
ny_in0_lote_ent:
    .incbin NY_RUTA_IN0_LOTE_ENT
    .global ny_in0_lote_ent_fin
ny_in0_lote_ent_fin:

    .balign 16
    .global ny_in0_lote_sal
ny_in0_lote_sal:
    .incbin NY_RUTA_IN0_LOTE_SAL
    .global ny_in0_lote_sal_fin
ny_in0_lote_sal_fin:

    .balign 16
    .global ny_in0_casos
ny_in0_casos:
    .incbin NY_RUTA_IN0_CASOS
    .global ny_in0_casos_fin
ny_in0_casos_fin:

    .balign 16
    .global ny_vww2_lote_ent
ny_vww2_lote_ent:
    .incbin NY_RUTA_VWW2_LOTE_ENT
    .global ny_vww2_lote_ent_fin
ny_vww2_lote_ent_fin:

    .balign 16
    .global ny_vww2_lote_sal
ny_vww2_lote_sal:
    .incbin NY_RUTA_VWW2_LOTE_SAL
    .global ny_vww2_lote_sal_fin
ny_vww2_lote_sal_fin:

    .balign 16
    .global ny_vww2_casos
ny_vww2_casos:
    .incbin NY_RUTA_VWW2_CASOS
    .global ny_vww2_casos_fin
ny_vww2_casos_fin:

    .balign 16
    .global ny_pd_lote_ent
ny_pd_lote_ent:
    .incbin NY_RUTA_PD_LOTE_ENT
    .global ny_pd_lote_ent_fin
ny_pd_lote_ent_fin:

    .balign 16
    .global ny_pd_lote_sal
ny_pd_lote_sal:
    .incbin NY_RUTA_PD_LOTE_SAL
    .global ny_pd_lote_sal_fin
ny_pd_lote_sal_fin:

    .balign 16
    .global ny_pd_casos
ny_pd_casos:
    .incbin NY_RUTA_PD_CASOS
    .global ny_pd_casos_fin
ny_pd_casos_fin:

#endif
