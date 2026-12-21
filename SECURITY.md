# Seguridad

## Cómo avisar de un fallo

Si encuentras un fallo de seguridad (en la red LAN, el guardado o la lectura de niveles y recursos),
**no abras un issue público**. Usa *Security → Report a vulnerability* en este repositorio
(aviso privado) y explica cómo reproducirlo.

## Qué protege el juego

| Parte | Protección |
|---|---|
| Internet | El juego no se conecta a Internet ni se actualiza solo: no descarga ni ejecuta nada. |
| Ejecutables | Se publican solo como releases de este repositorio, cada uno con su huella SHA-256 (`.sha256`). |
| Red LAN | Solo JSON, tamaños y frecuencias limitados, todo lo recibido se valida. Código de sala de 6 caracteres que no viaja por la red (reto-respuesta HMAC-SHA256) y bloqueo de 1 minuto tras 5 fallos. |
| Guardado | `save.json` se sanea al cargarlo: tipos, rangos y tamaño máximo; uno dañado se aparta como `.bad`. |
| Recursos | Ningún nombre de recurso puede salir de `assets/`. |
| Código | Sin `eval`, `exec`, `pickle`, `os.system` ni `subprocess` (lo comprueban los tests). |
| Repositorio | Sin tokens, claves de API ni secretos; la publicación usa el token automático de GitHub Actions. |

Más detalle en [docs/ESTANDARES.md](docs/ESTANDARES.md).
