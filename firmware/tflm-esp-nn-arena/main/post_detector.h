#ifndef NY_POST_DETECTOR_H
#define NY_POST_DETECTOR_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Swift: centro x,y y ancho,alto normalizados. TinyEngine: esquinas x0,y0,x1,y1
 * en píxeles del tensor 160x128. Ambos devuelven el número de personas. */
typedef struct { float a, b, c, d, score; } ny_caja;
enum { NY_SWIFT_FILAS=2268, NY_TE_MAX=10 };
unsigned ny_swift_personas(const int8_t filas[NY_SWIFT_FILAS*6], ny_caja trabajo[NY_SWIFT_FILAS]);
unsigned ny_te_personas(const float s32[4*5*18], const float s16[8*10*18],
                        const float s8[16*20*18], ny_caja cajas[NY_TE_MAX]);
#ifdef __cplusplus
}
#endif
#endif
