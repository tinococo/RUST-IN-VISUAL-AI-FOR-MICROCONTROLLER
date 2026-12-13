#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

// Filtro cúbico separable y cuantización a 22 bits de Pillow para RGB uint8.
// Se redondea y satura después de cada eje, como en la ruta de dos pasadas.
struct FiltroCubico {
  int primero, cantidad;
  int32_t pesos[52];  // 4 * (1920/160) + margen de redondeo.
};

inline double cubico(double x) {
  x = std::fabs(x);
  if (x < 1) return ((1.5*x - 2.5)*x)*x + 1;
  if (x < 2) return ((-0.5*x + 2.5)*x - 4)*x + 2;
  return 0;
}

inline bool preparar_filtros(FiltroCubico* filtros, int origen, int destino) {
  const double escala = double(origen)/destino;
  const double paso = std::max(1.0, escala);
  for (int i=0; i<destino; ++i) {
    auto& f = filtros[i];
    const double centro = (i+0.5)*escala;
    f.primero = std::max(0, int(centro-2*paso+0.5));
    f.cantidad = std::min(origen, int(centro+2*paso+0.5)) - f.primero;
    if (f.cantidad < 1 || f.cantidad > 52) return false;
    double pesos[52], suma=0;
    for (int j=0; j<f.cantidad; ++j) {
      pesos[j] = cubico((j+f.primero-centro+0.5)*(1.0/paso));
      suma += pesos[j];
    }
    for (int j=0; j<f.cantidad; ++j) {
      double w = pesos[j]/suma * (1 << 22);
      f.pesos[j] = int32_t(w + (w < 0 ? -0.5 : 0.5));
    }
  }
  return true;
}

inline uint8_t evaluar_filtro(const FiltroCubico& f, const uint8_t* datos, int salto) {
  int32_t suma = 1 << 21;
  datos += f.primero * salto;
  for (int j=0; j<f.cantidad; ++j) suma += datos[j * salto] * f.pesos[j];
  return uint8_t(std::max<int32_t>(0, std::min<int32_t>(255, suma >> 22)));
}
