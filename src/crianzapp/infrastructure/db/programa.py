"""Catálogo del programa en PostgreSQL (S4): cohortes y sesiones semanales.

Implementa `CatalogoPrograma` (application/authorization/acceso.py): la
autorización ya resolvió estudio y cohorte en el servidor; aquí solo se filtra
exactamente por esos UUID y se devuelven las sesiones publicadas.
"""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import Engine, text

from crianzapp.application.authorization.acceso import SesionPrograma


class CatalogoProgramaPostgres:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def sesiones(self, study: UUID, cohort: UUID) -> Sequence[SesionPrograma]:
        with self.engine.connect() as conn:
            filas = conn.execute(
                text("""
                SELECT s.id, s.number
                FROM program_session s
                JOIN program_cohort c ON c.id = s.cohort_id
                WHERE c.id = :cohort AND c.study_id = :study AND s.published
                ORDER BY s.number
                """),
                {"cohort": cohort, "study": study},
            ).all()
        return [SesionPrograma(id=fila.id, number=fila.number) for fila in filas]
