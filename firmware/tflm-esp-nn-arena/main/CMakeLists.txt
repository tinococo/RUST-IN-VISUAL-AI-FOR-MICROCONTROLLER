# Componente principal: main.cc (medición) y ny_modelos.S, generado en el
# directorio de build a partir de la lista de modelos (modelos y fixtures
# embebidos con .incbin desde su ruta, alineados a 16 B).
#
# Lista de modelos (parámetro de build, Fase I de 1chan): NY_MODELOS (variable de
# CMake, -D NY_MODELOS=<archivo>, o de entorno) apunta a un CSV con cabecera
#   nombre,modelo,entrada,salida,lote
# Rutas absolutas, relativas a la raíz del repositorio o con los prefijos "lab:"
# (NY_LAB_DIR) y "lotes:" (NY_LOTES_DIR). `lote` es opcional: un
# directorio con <nombre>_entradas.bin, <nombre>_salidas.bin y <nombre>_casos.txt
# (herramientas/preparar_lotes.py); los modelos con lote ejecutan F1.
# Sin NY_MODELOS se usa la lista por defecto del PR #68 (mcunet-in0,
# micronets-vww2-oficial y person-detect-tflm, con NY_LOTES_DIR como lote de los
# tres si está definido), con el mismo orden de datos embebidos.
set(ny_modelos_S "${CMAKE_CURRENT_BINARY_DIR}/ny_modelos.S")
set(ny_detector_src)
if(NY_DETECTOR_USB)
    set(ny_detector_src "detector_usb.cc" "post_detector.c")
    set(ny_detector_usb_value 1)
else()
    set(ny_detector_usb_value 0)
endif()
idf_component_register(SRCS ${ny_detector_src} "main.cc" "${ny_modelos_S}" "sha256.c"
                       INCLUDE_DIRS "."
                       REQUIRES esp_timer esp_hw_support esp_system esp_psram spi_flash efuse freertos esp_driver_tsens
                       PRIV_REQUIRES esp_driver_usb_serial_jtag)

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
    set(${var} "${valor}" PARENT_SCOPE)
endfunction()

# Filas "nombre|modelo|entrada|salida|lote".
set(ny_filas)
if(NOT DEFINED NY_MODELOS AND DEFINED ENV{NY_MODELOS})
    set(NY_MODELOS "$ENV{NY_MODELOS}")
endif()
if(DEFINED NY_MODELOS AND NOT "${NY_MODELOS}" STREQUAL "")
    file(TO_CMAKE_PATH "${NY_MODELOS}" ny_cfg)
    if(NOT IS_ABSOLUTE "${ny_cfg}")
        set(ny_cfg "${ny_repo}/${ny_cfg}")
    endif()
    if(NOT EXISTS "${ny_cfg}")
        message(FATAL_ERROR "No existe la lista de modelos ${ny_cfg} (NY_MODELOS)")
    endif()
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${ny_cfg}")
    file(STRINGS "${ny_cfg}" ny_lineas)
    list(POP_FRONT ny_lineas ny_cabecera)
    if(NOT ny_cabecera MATCHES "^nombre,modelo,entrada,salida,lote")
        message(FATAL_ERROR "Cabecera inesperada en ${ny_cfg}: ${ny_cabecera}")
    endif()
    foreach(l IN LISTS ny_lineas)
        if(l STREQUAL "" OR l MATCHES "^#")
            continue()
        endif()
        string(REPLACE "," ";" c "${l}")
        list(LENGTH c nc)
        if(nc LESS 4)
            message(FATAL_ERROR "Fila incompleta en ${ny_cfg}: ${l}")
        endif()
        set(campos)
        foreach(k RANGE 0 4)
            set(v "")
            if(k LESS nc)
                list(GET c ${k} v)
                string(STRIP "${v}" v)
            endif()
            if(k GREATER 0 AND NOT v STREQUAL "")
                # Prefijos: "lab:" = NY_LAB_DIR (padre del repositorio por
                # defecto); "lotes:" = variable de entorno NY_LOTES_DIR.
                if(v MATCHES "^lab:(.*)$")
                    set(v "${ny_lab}/${CMAKE_MATCH_1}")
                elseif(v MATCHES "^lotes:(.*)$")
                    if(NOT DEFINED ENV{NY_LOTES_DIR})
                        message(FATAL_ERROR "La lista usa lotes: y falta NY_LOTES_DIR")
                    endif()
                    file(TO_CMAKE_PATH "$ENV{NY_LOTES_DIR}" ny_lotes_env)
                    set(v "${ny_lotes_env}/${CMAKE_MATCH_1}")
                endif()
                file(TO_CMAKE_PATH "${v}" v)
                if(NOT IS_ABSOLUTE "${v}")
                    set(v "${ny_repo}/${v}")
                endif()
            endif()
            list(APPEND campos "${v}")
        endforeach()
        string(REPLACE ";" "|" fila "${campos}")
        list(APPEND ny_filas "${fila}")
    endforeach()
else()
    ny_ruta(m_in0 NY_MODELO_MCUNET_IN0 "${ny_lab}/upstream/mcunet-release/mcunet-10fps_imagenet.tflite")
    ny_ruta(m_vww2 NY_MODELO_MICRONETS_VWW2 "${ny_lab}/upstream/mlzoo-micronets/vww2_50_50_INT8.tflite")
    ny_ruta(m_pd NY_MODELO_PERSON_DETECT "${ny_lab}/RUST-IN-VISUAL-AI-FOR-MICROCONTROLLER/.vision-data/person_detect.tflite")
    set(fx_in0 "${ny_repo}/results/modelos/tinyai-tflite-auditado/mcunet-in0/fixtures")
    set(fx_vww2 "${ny_repo}/results/modelos/tinyai-tflite-auditado/micronets-vww2-oficial/fixtures")
    set(fx_pd "${ny_repo}/results/runtime/mcu-arena-tflm-esp32s3/fixtures/person-detect-tflm/fixtures")
    set(ny_lote_def "")
    if(DEFINED ENV{NY_LOTES_DIR})
        file(TO_CMAKE_PATH "$ENV{NY_LOTES_DIR}" ny_lote_def)
    endif()
    list(APPEND ny_filas
        "mcunet-in0|${m_in0}|${fx_in0}/entrada.bin|${fx_in0}/salida_tflite.bin|${ny_lote_def}"
        "micronets-vww2-oficial|${m_vww2}|${fx_vww2}/entrada.bin|${fx_vww2}/salida_tflite.bin|${ny_lote_def}"
        "person-detect-tflm|${m_pd}|${fx_pd}/entrada.bin|${fx_pd}/salida_tflite.bin|${ny_lote_def}")
endif()

# --- Generación de ny_modelos.S y ny_modelos.inc --------------------------------
# Orden de los datos en .rodata: por modelo, modelo/entrada/salida; después, los
# lotes de F1 de todos los modelos (el mismo orden que el modelos.S del PR #68).
set(ny_S "/* Generado por main/CMakeLists.txt: no editar. */\n    .section .rodata.ny_datos, \"a\"\n")
set(ny_S_lotes "")
set(ny_inc "// Generado por main/CMakeLists.txt: no editar.\n")
set(ny_tabla "")
set(ny_deps)
set(ny_f1 0)
set(ny_i 0)
macro(ny_incbin texto simbolo ruta)
    if(NOT EXISTS "${ruta}")
        message(FATAL_ERROR "No existe ${ruta}")
    endif()
    list(APPEND ny_deps "${ruta}")
    string(APPEND ${texto} "\n    .balign 16\n    .global ${simbolo}\n${simbolo}:\n    .incbin \"${ruta}\"\n    .global ${simbolo}_fin\n${simbolo}_fin:\n")
    string(APPEND ny_inc "extern const uint8_t ${simbolo}[], ${simbolo}_fin[];\n")
endmacro()
foreach(fila IN LISTS ny_filas)
    string(REPLACE "|" ";" c "${fila}")
    list(GET c 0 nombre)
    list(GET c 1 r_modelo)
    list(GET c 2 r_ent)
    list(GET c 3 r_sal)
    list(GET c 4 r_lote)
    set(p "ny_m${ny_i}")
    ny_incbin(ny_S ${p}_modelo "${r_modelo}")
    ny_incbin(ny_S ${p}_entrada "${r_ent}")
    ny_incbin(ny_S ${p}_salida "${r_sal}")
    set(lote_ptrs "")
    if(NOT r_lote STREQUAL "")
        set(ny_f1 1)
        ny_incbin(ny_S_lotes ${p}_lote_ent "${r_lote}/${nombre}_entradas.bin")
        ny_incbin(ny_S_lotes ${p}_lote_sal "${r_lote}/${nombre}_salidas.bin")
        ny_incbin(ny_S_lotes ${p}_casos "${r_lote}/${nombre}_casos.txt")
        set(lote_ptrs ", ${p}_lote_ent, ${p}_lote_ent_fin, ${p}_lote_sal, ${p}_lote_sal_fin, ${p}_casos, ${p}_casos_fin")
    endif()
    string(APPEND ny_tabla "    {\"${nombre}\", ${p}_modelo, ${p}_modelo_fin, ${p}_entrada, ${p}_entrada_fin, ${p}_salida, ${p}_salida_fin${lote_ptrs}},\n")
    math(EXPR ny_i "${ny_i} + 1")
endforeach()
if(ny_i EQUAL 0)
    message(FATAL_ERROR "La lista de modelos está vacía")
endif()
string(APPEND ny_inc "#define NY_TABLA_MODELOS \\\n")
string(REPLACE "\n" " \\\n" ny_tabla_macro "${ny_tabla}")
string(APPEND ny_inc "${ny_tabla_macro}\n")
file(CONFIGURE OUTPUT "${ny_modelos_S}" CONTENT "${ny_S}${ny_S_lotes}" @ONLY)
file(CONFIGURE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/ny_modelos.inc" CONTENT "${ny_inc}" @ONLY)
message(STATUS "NEUROYAMS: ${ny_i} modelos embebidos, NY_F1=${ny_f1}")
target_include_directories(${COMPONENT_LIB} PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
set_source_files_properties("${ny_modelos_S}" PROPERTIES OBJECT_DEPENDS "${ny_deps}")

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
# Máximo de operadores del perfil por operador (fase P). Por defecto 128 (PR #68).
if(NOT DEFINED NY_MAX_OPS)
    set(NY_MAX_OPS 128)
endif()

target_compile_definitions(${COMPONENT_LIB} PRIVATE
    NY_FW_GIT="${fw_git}"
    NY_FW_COMMIT="${fw_commit}"
    NY_TFLM_COMMIT="${tflm_commit}"
    NY_ESPNN_COMMIT="${espnn_commit}"
    NY_ARENA_BYTES=${NY_ARENA_BYTES}
    NY_MAX_OPS=${NY_MAX_OPS}
    NY_F1=${ny_f1}
    # Las mismas definiciones que esp-tflite-micro aplica a su biblioteca
    # (CMakeLists.txt:127-129), para que las cabeceras tengan la misma disposición.
    TF_LITE_STATIC_MEMORY
    TF_LITE_DISABLE_X86_NEON
    FLATBUFFERS_LOCALE_INDEPENDENT=0
    FLATBUFFERS_PREFER_PRINTF=1)
# Parámetros de ejecución opcionales (idf.py -D NY_INVOCACIONES=11 ...).
# NY_ARENA_PSRAM=1 reserva la arena en PSRAM (mismo diseño que el PR #73).
foreach(par NY_INVOCACIONES NY_PAUSA_CICLO_MS NY_F1_REPS NY_F1_CICLOS NY_ARENA_PSRAM
        NY_SALIDA_MAX_B NY_ESPNN_DOBLE_NUCLEO NY_ESPNN_SCRATCH_PRE NY_ESPNN_SCRATCH_PSRAM)
    if(DEFINED ${par})
        target_compile_definitions(${COMPONENT_LIB} PRIVATE ${par}=${${par}})
    endif()
endforeach()
target_compile_definitions(${COMPONENT_LIB} PRIVATE NY_DETECTOR_USB=${ny_detector_usb_value})
if(DEFINED NY_VARIANTE)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE NY_VARIANTE="${NY_VARIANTE}")
endif()
target_compile_options(${COMPONENT_LIB} PRIVATE $<$<COMPILE_LANGUAGE:CXX>:-std=gnu++17 -fno-rtti -fno-exceptions -Wno-unused-parameter>)
# post_detector.c usa «#pragma STDC FP_CONTRACT OFF», que GCC ignora. -ffp-contract=off
# aplica ese mismo efecto (sin fusionar multiplicación y suma en coma flotante), necesario
# para que el conteo coincida con la referencia del PC.
if(NY_DETECTOR_USB)
    set_source_files_properties(post_detector.c PROPERTIES
        COMPILE_OPTIONS "-ffp-contract=off;-Wno-unknown-pragmas;-Wno-array-parameter")
endif()

# Motor Rust AOT y postprocesado no_std, opcionales en el firmware de conteo.
if(NY_DETECTOR_USB AND NY_DETECTOR_RUST_LIB)
    add_prebuilt_library(ny_detector_rust "${NY_DETECTOR_RUST_LIB}")
    target_link_libraries(${COMPONENT_LIB} PRIVATE ny_detector_rust)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE NY_DETECTOR_RUST=1)
endif()
