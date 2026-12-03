"""Planificación de mantenimiento y registro web de clics sin enlace de identidad."""

from datetime import datetime, tzinfo
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from crianzapp.calendario import instante_utc
from crianzapp.config import ZONA_POR_DEFECTO, resolver_zona
from crianzapp.infrastructure.booster import VIGENCIA_MAXIMA, EnlacesBooster, WhatsAppSimulado
from crianzapp.infrastructure.db.consentimiento import bloquear_catalogo


class ClicsPostgres:
    def __init__(self, motor: Engine, synthetic: bool) -> None:
        self.motor = motor
        self.synthetic = synthetic

    def registrar(self, booster_id: str) -> None:
        with self.motor.begin() as conn:
            bloquear_catalogo(conn)
            conn.execute(
                text("SELECT booster_record_click(:id, :sintetico)"),
                {"id": UUID(booster_id), "sintetico": self.synthetic},
            )


def programar(
    conn: Connection, cuenta: UUID, slug: str, cuando: datetime | None = None, zona: tzinfo | None = None
) -> UUID | None:
    """Mantenimiento: crea un envío sintético si hay módulo publicado y opt-in."""
    conn.execute(text("SELECT id FROM identity_account WHERE id = :cuenta FOR UPDATE"), {"cuenta": cuenta})
    bloquear_catalogo(conn)
    fecha = instante_utc(cuando, zona or resolver_zona(ZONA_POR_DEFECTO)) if cuando is not None else None
    envio: UUID | None = conn.execute(
        text("""
            INSERT INTO booster_delivery (account_id, item_id, scheduled_at, expires_at)
            SELECT :cuenta, i.id, agenda.instante, agenda.instante + make_interval(secs => :segundos)
            FROM content_item i JOIN content_version v ON v.item_id = i.id AND v.status = 'publicada'
            CROSS JOIN LATERAL (SELECT coalesce(CAST(:fecha AS timestamptz), statement_timestamp()) AS instante) agenda
            WHERE i.slug = :slug AND booster_allowed(:cuenta, true) AND agenda.instante >= statement_timestamp()
            RETURNING id
        """),
        {"cuenta": cuenta, "slug": slug, "segundos": VIGENCIA_MAXIMA, "fecha": fecha},
    ).scalar_one_or_none()
    return envio


def generar_simulacion(conn: Connection, envio: UUID, enlaces: EnlacesBooster, canal: WhatsAppSimulado) -> bool:
    """Solo genera el texto local. Reserva el envío y vuelve a verificar opt-in."""
    cuenta = conn.execute(text("SELECT account_id FROM booster_delivery WHERE id = :id"), {"id": envio}).scalar()
    if cuenta is None:
        return False
    conn.execute(text("SELECT id FROM identity_account WHERE id = :cuenta FOR UPDATE"), {"cuenta": cuenta})
    bloquear_catalogo(conn)
    datos = conn.execute(
        text("""
            UPDATE booster_delivery d SET simulated_at = clock_timestamp()
            FROM content_item i
            WHERE d.id = :id AND d.item_id = i.id AND d.simulated_at IS NULL AND d.cancelled_at IS NULL
              AND d.scheduled_at <= clock_timestamp() AND d.expires_at > clock_timestamp()
              AND booster_allowed(d.account_id, true)
            RETURNING i.slug, floor(extract(epoch FROM d.expires_at))::bigint AS vence
        """),
        {"id": envio},
    ).one_or_none()
    if datos is None:
        return False
    canal.entregar(enlaces.firmar(envio, datos.slug, datos.vence))
    return True
