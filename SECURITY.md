# Seguridad

## Cómo avisar de un fallo

Si encuentras un fallo de seguridad (en el actualizador, la red LAN, el guardado o el instalador),
**no abras un issue público**. Usa *Security → Report a vulnerability* en este repositorio
(aviso privado) y explica cómo reproducirlo.

## Qué protege el juego

| Parte | Protección |
|---|---|
| Actualizaciones | Las versiones se publican en un repositorio de releases que solo contiene instaladores (el código es privado). Solo se instala una versión cuyo manifiesto esté firmado con la clave Ed25519 del proyecto (la privada no está en el repositorio), con SHA-256 y tamaño correctos y una versión mayor que la instalada. Solo HTTPS y solo dominios de GitHub. |
| Red LAN | Solo JSON, tamaños y frecuencias limitados, todo lo recibido se valida. Código de sala de 6 caracteres que no viaja por la red (reto-respuesta HMAC-SHA256) y bloqueo de 1 minuto tras 5 fallos. |
| Guardado | `save.json` se sanea al cargarlo: tipos, rangos y tamaño máximo; uno dañado se aparta como `.bad`. |
| Recursos | Ningún nombre de recurso puede salir de `assets/`. |
| Código | Sin `eval`, `exec`, `pickle` ni `os.system`; `subprocess` solo en el actualizador, para lanzar el instalador ya verificado (lo comprueban los tests). |

Más detalle en [ESTANDARES.md](ESTANDARES.md) y [ACTUALIZACIONES.md](ACTUALIZACIONES.md).
