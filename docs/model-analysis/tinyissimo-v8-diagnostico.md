# Diagnóstico de TinyissimoYOLO V8

## Qué domina cada presupuesto

En la entrada de 128 × 128, los C2f de los bloques 4 y 6 suman 14 155 776 MAC de convolución, el 31,5 % del total. El bloque 8 tiene más parámetros que cualquiera de ellos y opera a 4 × 4. Ahorrar pesos allí afectaría sobre todo al almacenamiento. Reducir el trabajo de los bloques 4 y 6 merece un ensayo de latencia. Ninguna de estas dos observaciones predice qué kernel consume más ciclos.

El mayor solapamiento de activaciones del grafo exportado ocurre antes de esos bloques. En el paso 54 conviven tres tensores FP32 de forma [1,16,64,64]. El primero contiene la convolución, el segundo su sigmoide y el tercero el producto que completa SiLU. Cada uno ocupa 262 144 B. Esta descomposición explica el pico de **786 432 B** con salidas independientes. El plan optimizado de Tract puede fusionar operaciones y también reservar memoria adicional para empaquetado, temporales y alineamiento. Para interpretar una medición hay que registrar ambos efectos.

## Hipótesis y pruebas propuestas

La ejecución instrumentada en x86-64 alcanzó cuatro kernels FMA de multiplicación y un kernel de sigmoide. El tamaño de baldosa 16×6 permite examinar cómo se reutilizan operandos dentro del bucle. Una primera prueba sería contar llamadas y bytes empaquetados por forma de convolución en una ejecución separada. Las paradas de depuración muestran que se entró en esas funciones y no dan su fracción de tiempo.

| Intervención candidata | RAM y almacenamiento | Latencia potencial | Riesgo para la exactitud y criterio experimental |
|---|---|---|---|
| Evaluar SiLU con lectura y escritura sobre el mismo tensor de uso exclusivo | Alto en el paso 54. Bajo ese supuesto concreto, de tres buffers se pasa a uno y se evitan 524 288 B en ese paso. Recalcular el máximo global | Menor tráfico si el backend hoy materializa los tres tensores | Mantener FP32 y fórmula de la sigmoide. Verificar alias, último consumidor y salidas por nodo con valores extremos. Medir asignaciones antes de implementar |
| Compartir almacenamiento entre activaciones con vidas disjuntas | Puede reducir la reserva de una arena frente a mantener todos los buffers. El calendario fija qué valores necesitan coexistir | Posible reducción de asignaciones. El empaquetado puede añadir copias | Conservar los saltos a Concat y los residuales. Comprobar que dos rangos físicos superpuestos tengan vidas disjuntas, incluyendo el instante de escritura |
| Examinar el empaquetado de pesos y entradas en los bloques 4 y 6 | Preempaquetar pesos puede aumentar el almacenamiento persistente. Medir scratch por capa | Potencial alto si el perfil confirma costes de empaquetado o multiplicación | Misma precisión y pesos. Registrar cambios de orden de acumulación, comparar errores y medir preparación separada de inferencia repetida |
| Explorar INT8 tras obtener pesos entrenados | Un tensor FP32 de 262 144 B ocuparía 65 536 B en INT8. Acumuladores, escalas y conversiones añaden memoria | Depende del soporte real del kernel y del coste de recuantización en el destino | Riesgo alto para calibración y DFL. Medir saturación, error por operador y mAP en un conjunto reservado |

Para cada ensayo, fijar hash de modelo y fixtures, backend, compilador, flags, afinidad o reloj y configuración de memoria. Comparar una intervención por vez. En host, medir por separado inicialización, inferencia estable y perfil instrumentado. En ESP32-S3, registrar memoria por región, stack, scratch, ciclos y latencia del binario Xtensa. La validación funcional realizada aquí cubre una entrada sintética y carece de etiquetas para calcular mAP.
