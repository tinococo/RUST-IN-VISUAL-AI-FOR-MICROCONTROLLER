# Gestión del proyecto

Estos documentos coordinan el trabajo de los agentes y del equipo. Hasta el 6 de diciembre de 2026 estaban solo en la carpeta de trabajo `NEUROYAMS-LAB/`, fuera del repositorio. Se incorporan para que `main` sea la fuente oficial de toda la investigación.

| Documento | Contenido |
|---|---|
| [Instrucciones para los agentes](INSTRUCCIONES-AGENTES.md) | Mandato científico, reglas obligatorias, instalación y tareas abiertas |
| [Plan de actividades](PLAN.md) | Actividades pendientes, en curso y terminadas |
| [Traspaso entre sesiones](HANDOFF.md) | Registro cronológico de avances, decisiones y pendientes de cada sesión |
| [Herramientas y versiones](ENVIRONMENT.md) | Auditoría del entorno: toolchains, entornos de Python, ESP-IDF, QEMU, ingeniería inversa y lecciones de medición |

## Procedencia

Son copias literales tomadas el 6 de diciembre de 2026. SHA-256 de los originales en el momento de la copia:

| Archivo | SHA-256 |
|---|---|
| `INSTRUCCIONES-AGENTES.md` | `1dc848249af46c9169081d1355d5bf34a56b20d2785de772ea3eb3aba5590f3f` |
| `PLAN.md` | `5dfe1b7ee9bce8a9f38874f17f1068b9c3f5e1106b212461f2a1d61d14903efe` |
| `HANDOFF.md` | `f4ccc881ae74dd32d726a4f8754d9463c4e5d976d2b630bb9843bea126d55d6e` |
| `ENVIRONMENT.md` | `34b2c8c1aae621687e2abaf4052dd88cf0e6bddb8369e18af7dcfbb661b4f126` |

Antes de incorporarlos se revisó que no contuvieran información privada: rutas de usuario, correos, credenciales ni tokens. No se encontró ninguna. Las únicas rutas que aparecen son las de la carpeta de trabajo (`D:/investigacion/NEUROYAMS-LAB/...`), de herramientas (`C:/esp`, `C:/Espressif`) o relativas al directorio personal (`~`). El usuario de GitHub `tinococo` ya es público en los commits.

## Mantenimiento

A partir de ahora, las actualizaciones de estos documentos se publican mediante PR contra `main`, como el resto de la investigación. Las copias de `NEUROYAMS-LAB/` se pueden seguir usando como borrador de trabajo entre sesiones, pero la versión que cuenta es la del repositorio.
