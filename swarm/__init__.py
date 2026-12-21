"""Swarm Python: remake de Swarm Gold (Reflexive Entertainment, 1998) en Python + pygame.

Paquetes:
    swarm.core   lógica pura, sin pygame: simulación, niveles, configuración, guardado, idiomas
    swarm.ui     todo lo que dibuja o escucha al jugador: bucle del juego, pantallas, HUD, controles
    swarm.lan    multijugador en red local
"""

# Versión única del juego: la leen el ejecutable y la publicación (X.Y.Z).
# Para publicar: súbela aquí en `dev` y llévala a `main`; GitHub Actions hace el resto (ver docs/PUBLICAR.md).
__version__ = "2.0.0"
