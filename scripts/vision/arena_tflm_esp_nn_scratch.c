/*
 * Shim de host para las funciones de ESP-NN (ESP32-S3) que calculan el tamaño del scratch.
 *
 * Lo compila scripts/vision/arena_tflm_esp_nn.py con clang, junto con
 * upstream/esp-nn/src/convolution/esp_nn_scratch_sizes_esp32s3.c (ESP-NN 1.6.0,
 * commit 9f16d67, Apache-2.0). Ese archivo es C puro y su cabecera indica que
 * también compila en un host (esp_nn_scratch_sizes_esp32s3.c:8-10). Así el
 * tamaño sale del mismo código que usa el firmware, sin reescribir su aritmética.
 *
 * Las funciones scratch_conv y scratch_dw rellenan las estructuras igual que el
 * glue de esp-tflite-micro (commit 131773e6):
 *   - conv.cc:139-167 y depthwise_conv.cc:267-296 (Prepare);
 *   - in_offset = 0, activación {-128, 127} y dilatación {0, 0};
 *   - filter_dims.channels = filter->dims->data[3].
 *
 * rama_conv y rama_dw solo etiquetan qué rama del getter fija el tamaño.
 * Reproducen las condiciones de esp_nn_conv_dispatch_esp32s3.h:303-404 y
 * :495-622 con los predicados de la propia cabecera. No alteran el tamaño.
 *
 * Compilación: -DCONFIG_ESP32S3_DATA_CACHE_SIZE=65536 o =32768 reproduce un
 * firmware con 64 KB o 32 KB de caché de datos (:249-255). Sin esa macro se
 * obtiene la variante «host», que toma el máximo de los dos caminos 3x3 (:256-268).
 */
#include <stdint.h>
#include <esp_nn_defs.h>
#include <esp_nn_esp32s3.h>
#include "esp_nn_conv_dispatch_esp32s3.h"

#ifdef _WIN32
#define EXPORTAR __declspec(dllexport)
#else
#define EXPORTAR __attribute__((visibility("default")))
#endif

static void dims(data_dims_t *d, int w, int h, int c, int extra)
{
    d->width = w;
    d->height = h;
    d->channels = c;
    d->extra = extra;
}

EXPORTAR int scratch_conv(int iw, int ih, int ic, int fw, int fh, int fc,
                          int ow, int oh, int oc, int sw, int sh, int pw, int ph)
{
    data_dims_t i, f, o;
    dims(&i, iw, ih, ic, 1);
    dims(&f, fw, fh, fc, 0);
    dims(&o, ow, oh, oc, 1);
    conv_params_t p = {.in_offset = 0, .out_offset = 0, .stride = {sw, sh},
                       .padding = {pw, ph}, .dilation = {0, 0}, .activation = {-128, 127}};
    return esp_nn_get_conv_scratch_size_esp32s3(&i, &f, &o, &p);
}

EXPORTAR int scratch_dw(int iw, int ih, int ic, int fw, int fh, int fc,
                        int ow, int oh, int oc, int mult, int sw, int sh, int pw, int ph)
{
    data_dims_t i, f, o;
    dims(&i, iw, ih, ic, 1);
    dims(&f, fw, fh, fc, 0);
    dims(&o, ow, oh, oc, 1);
    dw_conv_params_t p = {.in_offset = 0, .out_offset = 0, .ch_mult = mult, .stride = {sw, sh},
                          .padding = {pw, ph}, .dilation = {0, 0}, .activation = {-128, 127}};
    return esp_nn_get_depthwise_conv_scratch_size_esp32s3(&i, &f, &o, &p);
}

EXPORTAR int scratch_softmax(int ancho, int alto)
{
    return esp_nn_get_softmax_scratch_size_esp32s3(ancho, alto);
}

/* Códigos de rama de conv (los nombres están en el script de Python). */
EXPORTAR int rama_conv(int iw, int ih, int ic, int fw, int fh, int fc,
                       int ow, int oh, int oc, int sw, int sh, int pw, int ph)
{
    if (fc && fc < ic && ic % fc == 0 && ic / fc > 1 && oc % (ic / fc) == 0)
        return 1;                                              /* agrupada :311-322 */
    if (esp_nn_conv_s8_3x3_can_use(fw, fh, ic, oc)) {          /* :340 */
#if defined(CONFIG_ESP32S3_DATA_CACHE_SIZE)
        if (esp_nn_conv_s8_3x3_small_map_can_use(ic, oc, ow, oh, sw, sh))
            return 2;                                          /* 3x3 small map :250-254 */
#endif
        return 3;                                              /* 3x3 por lotes :255 */
    }
    if (fw == 1 && fh == 1 && pw == 0 && ph == 0 && sw == 1 && sh == 1) {   /* :353-354 */
        const int nc = (ic + 7) & ~7;
        int transpuesta = 2 * (8 * nc);
        if (iw * ih < 8)
            transpuesta = 0;
        const int existente = transpuesta + 64;
        const int lotes = esp_nn_conv_1x1_batched_work_bytes(ic, oc) + 64;
        int panel = esp_nn_conv_1x1_panel_scratch_size(ic, oc);
        if ((int32_t) ic * oc <= 24 * 1024)
            panel = 0;
        if (panel >= lotes && panel >= existente)
            return 4;                                          /* 1x1 panel OC :368-372 */
        if (lotes >= existente)
            return 5;                                          /* 1x1 por lotes :365-372 */
        return 6;                                              /* 1x1 transposición :357-364 */
    }
    if (fw * ic < 16 && fw * fh * ic >= 16)
        return 7;                                              /* im2col de filas cortas :378-380 */
    return 8;                                                  /* general: entrada rellenada + copia de filtro :382-402 */
}

/* Códigos de rama de depthwise. */
EXPORTAR int rama_dw(int iw, int ih, int ic, int fw, int fh, int fc,
                     int ow, int oh, int oc, int mult, int sw, int sh, int pw, int ph)
{
    data_dims_t i, f, o;
    dims(&i, iw, ih, ic, 1);
    dims(&f, fw, fh, fc, 0);
    dims(&o, ow, oh, oc, 1);
    dw_conv_params_t p = {.in_offset = 0, .out_offset = 0, .ch_mult = mult, .stride = {sw, sh},
                          .padding = {pw, ph}, .dilation = {0, 0}, .activation = {-128, 127}};
    if (ESP_NN_DW_S8_KX1 && mult == 1 && iw == 1 && fw == 1 && fh <= ESP_NN_DW_S8_KX1_MAX_TAPS &&
            ow == 1 && sw == 1 && pw == 0 && ic % 16 == 0)
        return 11;                                             /* (K,1) :518-522 */
    if (esp_nn_dw_s8_kxk_eligible_esp32s3(&f, &i, &p)) {
        esp_nn_dw_s8_kxk_layout_t l;
        esp_nn_dw_s8_kxk_layout_esp32s3(&i, &f, &o, &p, &l);
        return l.zero_copy ? 12 : 13;                          /* KxK s8 :525-527 */
    }
    if (mult == 1 && ic % 8 == 0) {
        if (fw == 3 && fh == 3) {
            if (ic % 16 == 0) {
                const int padw = pw + max(0, (ow - 1) * sw + fw - pw - iw);
                const int padh = ph + max(0, (oh - 1) * sh + fh - ph - ih);
                if (!(padw || padh))
                    return 14;                                 /* 3x3 s8 sin relleno :566 */
                return (iw + padw) * (ih + padh) * ic <= 40 * 1024 ? 15 : 16;   /* :543-564 */
            }
            return ic >= 12 ? 17 : 18;                         /* canales a 16 :568-578 / s16 ch=8 :579-582 */
        }
        const int filtro = fw * fh * ic * mult;
        return 2 * (filtro + iw * ih * ic) <= 48 * 1024 ? 19 : 20;   /* s16 / s16 en mosaico :587-594 */
    }
    if (mult == 1 && ic > 3)
        return 21;                                             /* canales a 8, s16 :596-614 */
    if (mult % 4 == 0)
        return 22;                                             /* multiplicador %4, s16 :615-617 */
    return 23;                                                 /* reserva mínima :621 */
}
