/* Contratos de despliegue de Swift-YOLO persona 192 y TinyEngine detection.
 * Ver scripts/vision/contrastar_post_detector.py para el contraste con MOT17. */
#include "post_detector.h"
#include <float.h>
#include <math.h>
#pragma STDC FP_CONTRACT OFF

static float minf2(float a, float b) { return a < b ? a : b; }
static float maxf2(float a, float b) { return a > b ? a : b; }

static float swift_coord(int8_t dato) {
    return minf2(1.0f, ((dato + 128) * 1.5067476034164429f) / 192.0f);
}

static float swift_iou(ny_caja a, ny_caja b) {
    /* Convención SSCMA: NMS usa el centro como origen de la intersección. */
    float w = minf2(a.a+a.c,b.a+b.c) - maxf2(a.a,b.a);
    float h = minf2(a.b+a.d,b.b+b.d) - maxf2(a.b,b.b);
    float i = maxf2(0,w)*maxf2(0,h);
    float u = a.c*a.d + b.c*b.d - i;
    return fabsf(u) < FLT_EPSILON ? 0 : i/u;
}

unsigned ny_swift_personas(const int8_t *filas, ny_caja *cajas) {
    unsigned n=0;
    /* Orden inverso de entrada y ordenación estable como emplace_front + sort. */
    for (unsigned k=NY_SWIFT_FILAS; k>0; --k) {
        const int8_t *p=filas + 6*(k-1);
        float score = ((p[4]+128)*1.5067476034164429f)/100.0f;
        if (score <= 0.25f) continue;
        unsigned j=n++;
        while (j && cajas[j-1].score < score) { cajas[j]=cajas[j-1]; --j; }
        cajas[j]=(ny_caja){swift_coord(p[0]),swift_coord(p[1]),swift_coord(p[2]),swift_coord(p[3]),score};
    }
    unsigned vivos=0;
    for (unsigned k=0; k<n; ++k) {
        unsigned j=0;
        while (j<vivos && swift_iou(cajas[j],cajas[k]) <= 0.45f) ++j;
        if (j==vivos) cajas[vivos++]=cajas[k];
    }
    for (unsigned k=1;k<vivos;++k) {
        ny_caja c=cajas[k];
        unsigned j=k;
        while (j && cajas[j-1].a > c.a) { cajas[j]=cajas[j-1]; --j; }
        cajas[j]=c;
    }
    return vivos;
}

static float sigmoide(float x) { return (float)(1.0/(1.0+exp(-(double)x))); }

static float te_iou(ny_caja a,ny_caja b) {
    float x0=maxf2(0,maxf2(a.a,b.a)), x1=maxf2(0,minf2(a.c,b.c));
    float y0=maxf2(0,maxf2(a.b,b.b)), y1=maxf2(0,minf2(a.d,b.d));
    float i=maxf2(0,x1-x0+0.001f)*maxf2(0,y1-y0+0.001f);
    return i/((a.c-a.a)*(a.d-a.b)+(b.c-b.a)*(b.d-b.b)-i);
}

unsigned ny_te_personas(const float *s32,const float *s16,const float *s8,ny_caja *cajas) {
    static const int anclas[3][3][2]={{{116,90},{156,198},{373,326}},
                                       {{30,61},{62,45},{59,119}},{{10,13},{16,30},{33,23}}};
    const float *salidas[3]={s32,s16,s8};
    ny_caja candidatas[NY_TE_MAX];
    unsigned n=0;
    for (unsigned nivel=0;nivel<3;++nivel) {
        unsigned stride=32u>>nivel, w=160/stride,h=128/stride;
        for (unsigned k=0;k<h*w*3 && n<NY_TE_MAX;++k) {
            const float *p=salidas[nivel]+6*k;
            float score=sigmoide(p[4])*sigmoide(p[5]);
            if (score<0.15f) continue;
            float cx=(sigmoide(p[0])+(k/3)%w)*stride;
            float cy=(sigmoide(p[1])+(k/3)/w)*stride;
            float sx=(float)(exp((double)p[2])*anclas[nivel][k%3][0]);
            float sy=(float)(exp((double)p[3])*anclas[nivel][k%3][1]);
            float x0=cx-sx/2, y0=cy-sy/2;
            candidatas[n++]=(ny_caja){x0,y0,x0+sx,y0+sy,score};
        }
    }
    unsigned vivos=0;
    while (vivos<n) {
        unsigned mejor=n;
        for (unsigned k=0;k<n;++k) {
            if (candidatas[k].score>0 &&
                (mejor==n || candidatas[k].score>candidatas[mejor].score)) mejor=k;
        }
        if (mejor==n) break;
        ny_caja actual=candidatas[mejor];
        cajas[vivos++]=actual;
        candidatas[mejor].score=0;
        for (unsigned k=0;k<n;++k)
            if (candidatas[k].score>0 && te_iou(actual,candidatas[k])>0.45f)
                candidatas[k].score=0;
    }
    return vivos;
}
