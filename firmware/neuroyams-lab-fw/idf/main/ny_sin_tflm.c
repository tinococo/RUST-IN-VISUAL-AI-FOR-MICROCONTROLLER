/* Sustitutos de ny_tflm.cc para el build B0 (NY_CON_TFLM=OFF): el firmware no contiene TFLM, ESP-NN
 * ni modelos embebidos; solo los motores de diagnóstico del núcleo Rust. Mismos nombres y firmas que
 * ny_plataforma.h, de modo que plataforma.c y el núcleo no cambian. */
#include "ny_plataforma.h"

void ny_tflm_iniciar(void) {}
int32_t ny_tflm_num_modelos(void) { return 0; }
int32_t ny_tflm_modelo(int32_t i, NyModeloC *out) { (void)i; (void)out; return NY_E_NO_PREPARADO; }
int32_t ny_tflm_preparar(int32_t i, int32_t perfilar, NyPreparadoC *out) {
    (void)i; (void)perfilar; (void)out;
    return NY_E_NO_PREPARADO;
}
int32_t ny_tflm_invocar(const uint8_t *entrada, size_t n, uint32_t *ciclos_invoke) {
    (void)entrada; (void)n; (void)ciclos_invoke;
    return NY_E_NO_PREPARADO;
}
const uint8_t *ny_tflm_salida(size_t *n) { if (n) *n = 0; return NULL; }
int32_t ny_tflm_perfil_n(void) { return 0; }
int32_t ny_tflm_perfil_op(int32_t k, const char **op, uint32_t *ciclos) {
    (void)k; (void)op; (void)ciclos;
    return NY_E_NO_PREPARADO;
}
size_t ny_tflm_mensajes(uint8_t *buf, size_t n) { (void)buf; (void)n; return 0; }
uint8_t *ny_tflm_liberar(size_t *n) { if (n) *n = 0; return NULL; }
uint32_t ny_tflm_arena_total(void) { return 0; }
const char *ny_tflm_opciones(void) { return "sin-tflm"; }
