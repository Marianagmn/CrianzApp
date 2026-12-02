"""Tres micro-módulos de ejemplo, uno por principio TBRI (plan S5, plan B).

Si la investigadora no entrega los micro-módulos reales, la biblioteca se
prueba con estos. Los redactó el equipo con palabras propias a partir de los
principios generales de TBRI; **no** copian el corpus (SUP-20) y llevan la marca
de ejemplo hasta que la investigadora los revise o los reemplace.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy import Engine, text

from crianzapp.domain.content.modelo import (
    Bloque,
    ContentItem,
    ContentVersion,
    Estado,
    EstadoAltText,
    Infografia,
    Principio,
    Resumen,
    Texto,
    bloque_a_dict,
)
from crianzapp.sinteticos.sembrado import uuid_de

AVISO = "Contenido de ejemplo del equipo, pendiente de revisión de la investigadora."
PUBLICADO = datetime(2026, 1, 19, 12, tzinfo=UTC)


def _version(slug: str, titulo: str, descripcion: str, minutos: int, bloques: tuple[Bloque, ...]) -> ContentVersion:
    return ContentVersion(
        id=uuid_de("version", f"{slug}:1"),
        item_id=uuid_de("item", slug),
        numero=1,
        estado=Estado.PUBLICADA,
        titulo=titulo,
        descripcion=descripcion,
        minutos=minutos,
        bloques=bloques,
        publicada_en=PUBLICADO,
    )


MODULOS: tuple[tuple[ContentItem, ContentVersion], ...] = (
    (
        ContentItem(uuid_de("item", "reconectar-en-dos-minutos"), "reconectar-en-dos-minutos", Principio.CONEXION, 1),
        _version(
            "reconectar-en-dos-minutos",
            "Reconectar en dos minutos",
            "Pequeños gestos diarios que le dicen a tu hijo o hija «estoy contigo».",
            10,
            (
                Texto(
                    "Por qué importa",
                    (
                        "Los niños y niñas se sienten seguros cuando notan que un adulto los ve y los escucha. "
                        "Esa seguridad hace más fácil que cooperen y que se calmen cuando algo sale mal.",
                        "No hace falta mucho tiempo: unos minutos de atención completa, varias veces al día, "
                        "valen más que una tarde entera con la cabeza en otra parte.",
                    ),
                ),
                Infografia(
                    recurso="ejemplo/rutina-de-reconexion.svg",
                    titulo="Tres pasos para reconectar",
                    alt_text=(
                        "Tres pasos para reconectar: bájate a su altura y mírale a los ojos; usa una voz cálida "
                        "y un toque amable; juega dos minutos siguiendo su idea."
                    ),
                    alt_estado=EstadoAltText.CORREGIDO,  # escrito por una persona: la imagen es SVG
                ),
                Texto(
                    "Pruébalo hoy",
                    (
                        "Elige un momento tranquilo, como la llegada del colegio o antes de dormir. "
                        "Deja el celular a un lado, ponte a su altura y pregúntale qué quiere jugar.",
                        "Durante dos minutos, sigue su idea sin corregir ni enseñar. Si se distrae, está bien: "
                        "lo importante es que sienta tu atención.",
                    ),
                ),
                Resumen(
                    (
                        "La conexión es la base para todo lo demás.",
                        "Mirada, voz cálida y juego breve son suficientes.",
                        "Varias veces al día, aunque sean pocos minutos.",
                    )
                ),
            ),
        ),
    ),
    (
        ContentItem(uuid_de("item", "agua-comida-y-calma"), "agua-comida-y-calma", Principio.EMPODERAMIENTO, 1),
        _version(
            "agua-comida-y-calma",
            "Agua, comida y calma",
            "Cómo el hambre, la sed y el cansancio cambian el comportamiento, y qué hacer antes de que pase.",
            12,
            (
                Texto(
                    "El cuerpo primero",
                    (
                        "Muchas pataletas empiezan en el cuerpo: hambre, sed, sueño o demasiado ruido. "
                        "Un niño con el cuerpo en desequilibrio tiene menos recursos para manejar sus emociones.",
                        "Atender esas necesidades antes de que se vuelvan urgentes es una forma de prevenir "
                        "conflictos, no de premiar.",
                    ),
                ),
                Texto(
                    "Ideas prácticas",
                    (
                        "Ofrece agua con frecuencia, sobre todo después de jugar o en días calurosos.",
                        "Ten a mano un refrigerio sencillo cada dos o tres horas.",
                        "Anticipa los cambios: «en cinco minutos guardamos los juguetes y vamos a comer».",
                    ),
                ),
                Resumen(
                    (
                        "Antes de corregir, revisa: ¿tiene hambre, sed o sueño?",
                        "Agua y refrigerios frecuentes ayudan a regular.",
                        "Avisar los cambios con tiempo reduce la resistencia.",
                    )
                ),
            ),
        ),
    ),
    (
        ContentItem(uuid_de("item", "corregir-con-calma"), "corregir-con-calma", Principio.CORRECCION, 1),
        _version(
            "corregir-con-calma",
            "Corregir con calma y con respeto",
            "Responder al comportamiento de forma breve y firme, cuidando la relación.",
            15,
            (
                Texto(
                    "Corregir es enseñar",
                    (
                        "Corregir no es castigar: es mostrar otra forma de hacer las cosas. "
                        "Funciona mejor cuando la relación está fuerte y el niño o niña se siente seguro.",
                        "Una buena corrección es rápida, se dirige al comportamiento y no a la persona, "
                        "y termina con la oportunidad de intentarlo de nuevo.",
                    ),
                ),
                Texto(
                    "Empieza por lo más suave",
                    (
                        "Muchas veces basta con un recordatorio en tono de juego o una pregunta: "
                        "«¿lo puedes pedir con respeto?».",
                        "Si no funciona, da dos opciones claras. Si la emoción es muy grande, primero ayuda "
                        "a calmar el cuerpo y después conversa.",
                        "Cuando lo logre, reconócelo: «así se pide, gracias».",
                    ),
                ),
                Resumen(
                    (
                        "Corregir es enseñar una alternativa.",
                        "Breve, firme y sobre el comportamiento.",
                        "Siempre termina con una nueva oportunidad y un reconocimiento.",
                    )
                ),
            ),
        ),
    ),
)


def sembrar_contenido(engine: Engine) -> int:
    """Inserta o actualiza los tres módulos de ejemplo publicados. Idempotente (uuid5)."""
    with engine.begin() as conn:
        for item, version in MODULOS:
            conn.execute(
                text("""
                INSERT INTO content_item (id, slug, principle, position) VALUES (:id, :slug, :principle, :position)
                ON CONFLICT (id) DO UPDATE SET principle = EXCLUDED.principle, position = EXCLUDED.position
                """),
                {"id": item.id, "slug": item.slug, "principle": item.principio.value, "position": item.orden},
            )
            conn.execute(
                text("""
                INSERT INTO content_version
                    (id, item_id, number, status, title, description, minutes, blocks, published_at)
                VALUES (:id, :item, :number, :status, :title, :description, :minutes,
                        CAST(:blocks AS jsonb), :published)
                ON CONFLICT (id) DO UPDATE SET title = EXCLUDED.title, description = EXCLUDED.description,
                    minutes = EXCLUDED.minutes, blocks = EXCLUDED.blocks
                """),
                {
                    "id": version.id,
                    "item": version.item_id,
                    "number": version.numero,
                    "status": version.estado.value,
                    "title": version.titulo,
                    "description": version.descripcion,
                    "minutes": version.minutos,
                    "blocks": json.dumps([bloque_a_dict(b) for b in version.bloques], ensure_ascii=False),
                    "published": version.publicada_en,
                },
            )
    return len(MODULOS)
