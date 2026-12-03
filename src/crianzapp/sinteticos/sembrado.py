"""Siembra el catálogo del programa con cohortes y sesiones sintéticas (S4).

Usa el mismo generador que las pruebas. Los UUID se derivan del código (uuid5),
así que sembrar dos veces deja exactamente lo mismo (idempotente). Solo para
desarrollo y pruebas: escribe con el rol de migraciones, nunca con el de la app.
"""

from __future__ import annotations

from datetime import date
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import Engine, text

from crianzapp.sinteticos.generador import generar

ESPACIO = uuid5(NAMESPACE_URL, "https://crianzapp.invalid/sinteticos")


def uuid_de(tipo: str, codigo: str) -> UUID:
    return uuid5(ESPACIO, f"{tipo}:{codigo}")


ESTUDIO_SINTETICO = uuid_de("estudio", "estudio-sintetico")


def sembrar_programa(
    engine: Engine, semilla: int = 42, cohortes: int = 3, semanas: int = 12, *, inicio: date | None = None
) -> dict[str, int]:
    opciones = {"inicio": inicio} if inicio is not None else {}
    datos = generar(semilla=semilla, cohortes=cohortes, por_cohorte=1, semanas=semanas, **opciones)
    with engine.begin() as conn:
        for cohorte in datos.cohortes:
            conn.execute(
                text("""
                INSERT INTO program_cohort (id, study_id, code, starts_on, weeks)
                VALUES (:id, :study, :code, :starts, :weeks)
                ON CONFLICT (id) DO UPDATE SET starts_on = EXCLUDED.starts_on, weeks = EXCLUDED.weeks
                """),
                {
                    "id": uuid_de("cohorte", cohorte.cohorte_id),
                    "study": ESTUDIO_SINTETICO,
                    "code": cohorte.cohorte_id,
                    "starts": cohorte.inicio,
                    "weeks": cohorte.semanas,
                },
            )
        for sesion in datos.sesiones:
            conn.execute(
                text("""
                INSERT INTO program_session (id, cohort_id, number, scheduled_on, principle)
                VALUES (:id, :cohort, :number, :fecha, :principio)
                ON CONFLICT (id) DO UPDATE SET scheduled_on = EXCLUDED.scheduled_on, principle = EXCLUDED.principle
                """),
                {
                    "id": uuid_de("sesion", sesion.sesion_id),
                    "cohort": uuid_de("cohorte", sesion.cohorte_id),
                    "number": sesion.semana,
                    "fecha": sesion.fecha,
                    "principio": sesion.principio,
                },
            )
    return {"cohortes": len(datos.cohortes), "sesiones": len(datos.sesiones)}
