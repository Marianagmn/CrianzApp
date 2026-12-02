"""Muro sintético para la demo 4 y el desarrollo (S13): publicaciones aprobadas y pendientes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from crianzapp.domain.muro.modelo import Estado, PreguntaSemanal, Publicacion

_BASE = datetime(2027, 3, 15, 20, tzinfo=UTC)
_TEXTOS = (
    (
        "victoria",
        True,
        None,
        "Hoy probé avisar cinco minutos antes de salir del parque y nos fuimos sin llanto. ¡Primera vez!",
    ),
    (
        "historia",
        False,
        "Mamá de dos",
        "Me cuesta no gritar en las mañanas. Estoy intentando preparar la ropa la noche anterior.",
    ),
    (
        "respuesta",
        True,
        None,
        "Para mí, el momento de conexión es el cuento antes de dormir: cinco minutos sin celular.",
    ),
    (
        "victoria",
        False,
        "Abuela Rosa",
        "Mi nieta me pidió perdón después de una pataleta. Lo practicamos con el módulo de corrección.",
    ),
    ("historia", True, None, "Publicación pendiente de revisión: no debe verse en el feed."),
)


class MuroSintetico:
    def publicaciones(self) -> list[Publicacion]:
        return [
            Publicacion(
                id=f"pub-{i}",
                tipo=tipo,
                texto=texto,
                anonima=anonima,
                alias=alias,
                semilla_avatar=f"semilla-sintetica-{i}",
                estado=Estado.PENDIENTE if i == len(_TEXTOS) - 1 else Estado.APROBADA,
                creada_en=_BASE - timedelta(hours=5 * i),
                reacciones={"apoyo": 3 + i, "identifica": i},
            )
            for i, (tipo, anonima, alias, texto) in enumerate(_TEXTOS)
        ]

    def pregunta(self) -> PreguntaSemanal:
        return PreguntaSemanal(11, "¿Cuál es tu momento favorito de conexión con tu hijo o hija esta semana?")
