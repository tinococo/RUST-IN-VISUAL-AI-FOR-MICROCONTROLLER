# Componente principal: main.cc (medición) y modelos.S (modelos y fixtures
# embebidos con .incbin, alineados a 16 B).
idf_component_register(SRCS "main.cc" "modelos.S" "sha256.c"
                       INCLUDE_DIRS "."
                       REQUIRES esp_timer esp_hw_support esp_system esp_psram spi_flash efuse freertos)

# --- Rutas de los datos embebidos -------------------------------------------
# NY_LAB_DIR es el directorio que contiene upstream/ y el repositorio. Por
# defecto, el padre del repositorio (firmware/tflm-esp-nn-arena/main -> ../../../..).
get_filename_component(ny_repo "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
if(DEFINED ENV{NY_LAB_DIR})
    file(TO_CMAKE_PATH "$ENV{NY_LAB_DIR}" ny_lab)
else()
    get_filename_component(ny_lab "${ny_repo}/.." ABSOLUTE)
endif()

function(ny_ruta var env_name por_defecto)
    if(DEFINED ENV{${env_name}})
        file(TO_CMAKE_PATH "$ENV{${env_name}}" valor)
    else()
        set(valor "${por_defecto}")
    endif()
    if(NOT EXISTS "${valor}")
        message(FATAL_ERROR "No existe ${valor} (${env_name})")
    endif()
    set(${var} "${valor}" PARENT_SCOPE)
endfunction()

ny_ruta(m_in0 NY_MODELO_MCUNET_IN0 "${ny_lab}/upstream/mcunet-release/mcunet-10fps_imagenet.tflite")
ny_ruta(m_vww2 NY_MODELO_MICRONETS_VWW2 "${ny_lab}/upstream/mlzoo-micronets/vww2_50_50_INT8.tflite")
ny_ruta(m_pd NY_MODELO_PERSON_DETECT "${ny_lab}/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/.vision-data/person_detect.tflite")
set(fx_in0 "${ny_repo}/results/tinyai-tflite-auditado/mcunet-in0/fixtures")
set(fx_vww2 "${ny_repo}/results/tinyai-tflite-auditado/micronets-vww2-oficial/fixtures")
set(fx_pd "${ny_repo}/results/mcu-arena-tflm-esp32s3/fixtures/person-detect-tflm/fixtures")

set(ny_datos
    NY_RUTA_IN0_MODELO "${m_in0}"
    NY_RUTA_IN0_ENTRADA "${fx_in0}/entrada.bin"
    NY_RUTA_IN0_SALIDA "${fx_in0}/salida_tflite.bin"
    NY_RUTA_VWW2_MODELO "${m_vww2}"
    NY_RUTA_VWW2_ENTRADA "${fx_vww2}/entrada.bin"
    NY_RUTA_VWW2_SALIDA "${fx_vww2}/salida_tflite.bin"
    NY_RUTA_PD_MODELO "${m_pd}"
    NY_RUTA_PD_ENTRADA "${fx_pd}/entrada.bin"
    NY_RUTA_PD_SALIDA "${fx_pd}/salida_tflite.bin")
set(ny_defs)
set(ny_deps)
list(LENGTH ny_datos n)
math(EXPR ultimo "${n} - 1")
foreach(i RANGE 0 ${ultimo} 2)
    math(EXPR j "${i} + 1")
    list(GET ny_datos ${i} macro)
    list(GET ny_datos ${j} ruta)
    if(NOT EXISTS "${ruta}")
        message(FATAL_ERROR "No existe ${ruta}")
    endif()
    list(APPEND ny_defs "${macro}=\"${ruta}\"")
    list(APPEND ny_deps "${ruta}")
endforeach()
set_source_files_properties(modelos.S PROPERTIES
    COMPILE_DEFINITIONS "${ny_defs}"
    OBJECT_DEPENDS "${ny_deps}")

# --- Procedencia impresa en la cabecera ---------------------------------------
function(ny_git var dir)
    execute_process(COMMAND git -C "${dir}" describe --always --dirty --abbrev=12 --tags
                    OUTPUT_VARIABLE salida OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
    if(NOT salida)
        set(salida "desconocido")
    endif()
    set(${var} "${salida}" PARENT_SCOPE)
endfunction()
function(ny_commit var dir)
    execute_process(COMMAND git -C "${dir}" rev-parse HEAD
                    OUTPUT_VARIABLE salida OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
    if(NOT salida)
        set(salida "desconocido")
    endif()
    set(${var} "${salida}" PARENT_SCOPE)
endfunction()
ny_git(fw_git "${ny_repo}")
ny_commit(fw_commit "${ny_repo}")
ny_commit(tflm_commit "$ENV{NY_ESP_TFLITE_MICRO_DIR}")
ny_commit(espnn_commit "$ENV{NY_ESP_NN_DIR}")
if(NOT DEFINED NY_ARENA_BYTES)
    # 240 KiB: 256 KiB desborda dram0_0_seg por 3016 B con IDF v5.5.4. Margen de
    # ~80 KB sobre la mayor predicción (mcunet-in0: 164 048 B, PR #64).
    set(NY_ARENA_BYTES 245760)
endif()

target_compile_definitions(${COMPONENT_LIB} PRIVATE
    NY_FW_GIT="${fw_git}"
    NY_FW_COMMIT="${fw_commit}"
    NY_TFLM_COMMIT="${tflm_commit}"
    NY_ESPNN_COMMIT="${espnn_commit}"
    NY_ARENA_BYTES=${NY_ARENA_BYTES}
    # Las mismas definiciones que esp-tflite-micro aplica a su biblioteca
    # (CMakeLists.txt:127-129), para que las cabeceras tengan la misma disposición.
    TF_LITE_STATIC_MEMORY
    TF_LITE_DISABLE_X86_NEON
    FLATBUFFERS_LOCALE_INDEPENDENT=0
    FLATBUFFERS_PREFER_PRINTF=1)
target_compile_options(${COMPONENT_LIB} PRIVATE $<$<COMPILE_LANGUAGE:CXX>:-std=gnu++17 -fno-rtti -fno-exceptions -Wno-unused-parameter>)
