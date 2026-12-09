# NEUROYAMS LAB, firmware ESP-IDF: plataforma (C), motor TFLM + ESP-NN (C++), modelos
# embebidos y núcleo Rust del protocolo v1 (biblioteca estática compilada por
# herramientas/compilar.ps1 antes de idf.py; su ruta llega en NY_NUCLEO_LIB).
# NY_CON_TFLM=OFF (variable de entorno o -D) da el build B0 de la Fase II: sin TFLM, sin ESP-NN y sin modelos
# embebidos (solo motores de diagnóstico). Por defecto es ON.
if(DEFINED ENV{NY_CON_TFLM})
    set(NY_CON_TFLM "$ENV{NY_CON_TFLM}")
elseif(NOT DEFINED NY_CON_TFLM)
    set(NY_CON_TFLM ON)
endif()
if(NY_CON_TFLM)
    set(ny_fuentes "plataforma.c" "ny_tflm.cc" "modelos.S")
else()
    set(ny_fuentes "plataforma.c" "ny_sin_tflm.c")
endif()
idf_component_register(SRCS ${ny_fuentes}
                       INCLUDE_DIRS "."
                       REQUIRES esp_timer esp_hw_support esp_system esp_psram spi_flash efuse
                                freertos esp_driver_usb_serial_jtag mbedtls)

# --- Núcleo Rust -------------------------------------------------------------
if(NOT DEFINED ENV{NY_NUCLEO_LIB})
    message(FATAL_ERROR "Falta NY_NUCLEO_LIB (libneuroyams_lab_idf_ffi.a); usa herramientas/compilar.ps1")
endif()
file(TO_CMAKE_PATH "$ENV{NY_NUCLEO_LIB}" ny_nucleo_lib)
if(NOT EXISTS "${ny_nucleo_lib}")
    message(FATAL_ERROR "No existe ${ny_nucleo_lib}")
endif()
add_prebuilt_library(ny_nucleo "${ny_nucleo_lib}")
target_link_libraries(${COMPONENT_LIB} PRIVATE ny_nucleo)
# ny_nucleo_ejecutar solo se referencia desde plataforma.c; se fuerza por si el orden cambia.
target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--undefined=ny_nucleo_ejecutar")

# --- Modelos embebidos (mismas rutas por defecto que firmware/tflm-esp-nn-arena) ----
get_filename_component(ny_repo "${CMAKE_CURRENT_LIST_DIR}/../../../.." ABSOLUTE)
if(DEFINED ENV{NY_LAB_DIR})
    file(TO_CMAKE_PATH "$ENV{NY_LAB_DIR}" ny_lab)
else()
    get_filename_component(ny_lab "${ny_repo}/.." ABSOLUTE)
endif()

if(NY_CON_TFLM)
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
ny_ruta(m_ck2c3 NY_MODELO_COLABNAS_K2_C3 "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_k_2_c_3.tflite")
ny_ruta(m_ck4c5 NY_MODELO_COLABNAS_K4_C5 "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_k_4_c_5.tflite")
ny_ruta(m_ck8c5 NY_MODELO_COLABNAS_K8_C5 "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_k_8_c_5.tflite")
ny_ruta(m_wvanas NY_MODELO_WV_ANAS_BENALLA "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_anas_benalla.tflite")
ny_ruta(m_wvapi NY_MODELO_WV_APIGHETTI "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_apighetti.tflite")
ny_ruta(m_wvben NY_MODELO_WV_BENX13 "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_benx13.tflite")
ny_ruta(m_wvhal NY_MODELO_WV_MOHAMMAD_HALLAQ "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_mohammad_hallaq.tflite")
ny_ruta(m_wvsamy NY_MODELO_WV_SAMY "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_samy.tflite")
ny_ruta(m_wvymac NY_MODELO_WV_YMAC "${ny_lab}/upstream/Wake_Vision/model_zoo/wv_quality_ymac.tflite")
ny_ruta(m_nuta NY_MODELO_NANOU_TINYAGRI "${ny_lab}/upstream/Nano-U/models/TinyAgri/nanou.tflite")
ny_ruta(m_nubg NY_MODELO_NANOU_BOTANICGARDEN "${ny_lab}/upstream/Nano-U/models/BotanicGarden/nanou.tflite")
set_source_files_properties(modelos.S PROPERTIES
    COMPILE_DEFINITIONS "NY_RUTA_IN0_MODELO=\"${m_in0}\";NY_RUTA_VWW2_MODELO=\"${m_vww2}\";NY_RUTA_PD_MODELO=\"${m_pd}\";NY_RUTA_CK2C3_MODELO=\"${m_ck2c3}\";NY_RUTA_CK4C5_MODELO=\"${m_ck4c5}\";NY_RUTA_CK8C5_MODELO=\"${m_ck8c5}\";NY_RUTA_WVANAS_MODELO=\"${m_wvanas}\";NY_RUTA_WVAPI_MODELO=\"${m_wvapi}\";NY_RUTA_WVBEN_MODELO=\"${m_wvben}\";NY_RUTA_WVHAL_MODELO=\"${m_wvhal}\";NY_RUTA_WVSAMY_MODELO=\"${m_wvsamy}\";NY_RUTA_WVYMAC_MODELO=\"${m_wvymac}\";NY_RUTA_NUTA_MODELO=\"${m_nuta}\";NY_RUTA_NUBG_MODELO=\"${m_nubg}\""
    OBJECT_DEPENDS "${m_in0};${m_vww2};${m_pd};${m_ck2c3};${m_ck4c5};${m_ck8c5};${m_wvanas};${m_wvapi};${m_wvben};${m_wvhal};${m_wvsamy};${m_wvymac};${m_nuta};${m_nubg}")
endif()

# --- Procedencia -----------------------------------------------------------------
function(ny_git var dir)
    execute_process(COMMAND git -C "${dir}" describe --always --dirty --abbrev=12
                    OUTPUT_VARIABLE salida OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
    if(NOT salida)
        set(salida "")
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
ny_commit(tflm_commit "$ENV{NY_ESP_TFLITE_MICRO_DIR}")
ny_commit(espnn_commit "$ENV{NY_ESP_NN_DIR}")
if(NOT DEFINED NY_ARENA_BYTES)
    # 240 KiB, como en el firmware de 1chan: 256 KiB desborda dram0_0_seg con IDF v5.5.4.
    set(NY_ARENA_BYTES 245760)
endif()

target_compile_definitions(${COMPONENT_LIB} PRIVATE
    NY_FW_VERSION="0.2.0"
    NY_FW_GIT="${fw_git}"
    NY_TFLM_COMMIT="${tflm_commit}"
    NY_ESPNN_COMMIT="${espnn_commit}"
    NY_ARENA_BYTES=${NY_ARENA_BYTES}
    # Las mismas definiciones que esp-tflite-micro aplica a su biblioteca, para que las
    # cabeceras tengan la misma disposición (copiado de firmware/tflm-esp-nn-arena).
    TF_LITE_STATIC_MEMORY
    TF_LITE_DISABLE_X86_NEON
    FLATBUFFERS_LOCALE_INDEPENDENT=0
    FLATBUFFERS_PREFER_PRINTF=1)
target_compile_options(${COMPONENT_LIB} PRIVATE $<$<COMPILE_LANGUAGE:CXX>:-std=gnu++17 -fno-rtti -fno-exceptions -Wno-unused-parameter>)
