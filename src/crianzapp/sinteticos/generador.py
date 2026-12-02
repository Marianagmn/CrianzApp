"""Generador de datos sintéticos de CrianzApp (S4).

Todo el proyecto prueba con estos datos hasta tener el aval de ética
(SUP-19): permisos por cohorte (S4), métricas de adherencia y dashboard (S7-S8),
supresión de celdas pequeñas (S8), escalamiento por estrés e inactividad (S9).

Principios:
- **Reproducible:** la misma semilla produce exactamente los mismos datos.
- **Sin datos personales:** no hay nombres, correos, documentos, direcciones
  ni fechas de nacimiento; solo seudónimos (`P-0001`) y rangos (SUP-05).
- **Con forma de estudio real:** cohortes con sesiones semanales y perfiles de
  adherencia distintos, para que las métricas y alertas tengan algo que medir.

Los valores por defecto siguen los supuestos del equipo: check-in 1-5
(SUP-03), inactividad de 7 días (SUP-04), asistencia marcada por el
facilitador (SUP-07) y caracterización por rangos (SUP-05, borrador).
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

# Caracterización mínima por rangos (SUP-05, tipo A: borrador hasta la firma).
# Son los mismos códigos de recursos/onboarding/caracterizacion.yaml (una prueba lo exige).
RANGOS_EDAD_CUIDADOR = ("r18_24", "r25_34", "r35_44", "r45_54", "r55_mas")
RELACIONES = ("madre", "padre", "abuela_abuelo", "otro_familiar", "cuidador_no_familiar")
NIVELES_EDUCATIVOS = ("primaria", "secundaria", "tecnica_tecnologica", "universitaria", "posgrado")
RANGOS_EDAD_NINO = ("r0_1", "r1_2", "r3_4", "r5_6")  # primera infancia, SUP-06

PRINCIPIOS = ("conexion", "empoderamiento", "correccion")
TIPOS_EVENTO = (
    "inicio_sesion",
    "modulo_completado",
    "checkin_enviado",
    "checkin_respondido",
    "practica_hogar",
    "booster_enviado",
    "booster_clic",
)


@dataclass(frozen=True)
class Perfil:
    """Patrón de adherencia: probabilidades semanales y cuándo se deja de participar."""

    nombre: str
    peso: float  # proporción de participantes con este perfil
    dias_activos_por_semana: tuple[int, int]
    prob_modulo: float  # por día activo
    prob_responder_checkin: float
    prob_practica: float
    prob_clic_booster: float
    prob_asistencia: float  # sesión sincrónica semanal
    estres_base: tuple[int, int]
    abandona_en_semana: tuple[int, int] | None = None


PERFILES = (
    Perfil("comprometido", 0.45, (3, 6), 0.55, 0.9, 0.7, 0.6, 0.9, (1, 3)),
    Perfil("irregular", 0.35, (1, 3), 0.35, 0.55, 0.35, 0.3, 0.6, (2, 4)),
    Perfil("abandono", 0.20, (2, 4), 0.4, 0.6, 0.3, 0.25, 0.7, (3, 5), abandona_en_semana=(3, 6)),
)


@dataclass(frozen=True)
class Cohorte:
    cohorte_id: str
    inicio: date
    semanas: int
    facilitador_id: str


@dataclass(frozen=True)
class SesionPrograma:
    sesion_id: str
    cohorte_id: str
    semana: int
    fecha: date
    principio: str


@dataclass(frozen=True)
class Participante:
    participant_id: str  # seudónimo; nunca se enlaza con una identidad en estos datos
    cohorte_id: str
    perfil: str
    rango_edad_cuidador: str
    relacion: str
    nivel_educativo: str
    rango_edad_nino: str


@dataclass(frozen=True)
class Evento:
    participant_id: str
    tipo: str
    momento: datetime
    valor: int | None = None  # estrés 1-5 en checkin_respondido
    detalle: str | None = None  # principio del módulo o de la práctica


@dataclass(frozen=True)
class Asistencia:
    sesion_id: str
    participant_id: str
    asistio: bool


@dataclass
class DatosSinteticos:
    semilla: int
    cohortes: list[Cohorte] = field(default_factory=list)
    sesiones: list[SesionPrograma] = field(default_factory=list)
    participantes: list[Participante] = field(default_factory=list)
    eventos: list[Evento] = field(default_factory=list)
    asistencias: list[Asistencia] = field(default_factory=list)

    def como_dict(self) -> dict[str, Any]:
        def fila(obj: Any) -> dict[str, Any]:
            return {k: v.isoformat() if isinstance(v, date) else v for k, v in asdict(obj).items()}

        return {
            "semilla": self.semilla,
            "cohortes": [fila(c) for c in self.cohortes],
            "sesiones": [fila(s) for s in self.sesiones],
            "participantes": [fila(p) for p in self.participantes],
            "eventos": [fila(e) for e in self.eventos],
            "asistencias": [fila(a) for a in self.asistencias],
        }


def generar(
    semilla: int = 42,
    cohortes: int = 3,
    por_cohorte: int = 12,
    semanas: int = 12,
    inicio: date = date(2027, 1, 18),  # S5 del plan: primer lunes con programa
) -> DatosSinteticos:
    """Genera cohortes, sesiones semanales, participantes, eventos y asistencia."""
    if cohortes < 1 or por_cohorte < 1 or semanas < 1:
        raise ValueError("cohortes, por_cohorte y semanas deben ser al menos 1")
    # Datos de prueba reproducibles por semilla, no criptografía: B311/S311 no aplican aquí.
    azar = random.Random(semilla)  # noqa: S311  # nosec B311
    datos = DatosSinteticos(semilla=semilla)
    numero = 0

    for c in range(cohortes):
        cohorte = Cohorte(
            cohorte_id=f"C-{c + 1:02d}",
            inicio=inicio + timedelta(weeks=2 * c),  # cohortes escalonadas
            semanas=semanas,
            facilitador_id=f"F-{c + 1:02d}",
        )
        datos.cohortes.append(cohorte)
        for s in range(semanas):
            datos.sesiones.append(
                SesionPrograma(
                    sesion_id=f"{cohorte.cohorte_id}-S{s + 1:02d}",
                    cohorte_id=cohorte.cohorte_id,
                    semana=s + 1,
                    fecha=cohorte.inicio + timedelta(weeks=s, days=2),  # miércoles
                    principio=PRINCIPIOS[s % len(PRINCIPIOS)],
                )
            )
        for _ in range(por_cohorte):
            numero += 1
            perfil = azar.choices(PERFILES, weights=[p.peso for p in PERFILES])[0]
            participante = Participante(
                participant_id=f"P-{numero:04d}",
                cohorte_id=cohorte.cohorte_id,
                perfil=perfil.nombre,
                rango_edad_cuidador=azar.choice(RANGOS_EDAD_CUIDADOR),
                relacion=azar.choices(RELACIONES, weights=(55, 25, 10, 6, 4))[0],
                nivel_educativo=azar.choice(NIVELES_EDUCATIVOS),
                rango_edad_nino=azar.choice(RANGOS_EDAD_NINO),
            )
            datos.participantes.append(participante)
            _actividad(azar, datos, cohorte, participante, perfil)

    datos.eventos.sort(key=lambda e: (e.momento, e.participant_id, e.tipo))
    return datos


def _actividad(azar: random.Random, datos: DatosSinteticos, cohorte: Cohorte, p: Participante, perfil: Perfil) -> None:
    ultima_semana = cohorte.semanas
    if perfil.abandona_en_semana:
        ultima_semana = min(cohorte.semanas, azar.randint(*perfil.abandona_en_semana))
    estres = azar.randint(*perfil.estres_base)

    for semana in range(cohorte.semanas):
        lunes = cohorte.inicio + timedelta(weeks=semana)
        activo = semana < ultima_semana

        # Booster semanal: se envía a todos mientras dure la cohorte (RC-19.4).
        envio = datetime.combine(lunes, time(9, 0))
        datos.eventos.append(Evento(p.participant_id, "booster_enviado", envio))
        if activo and azar.random() < perfil.prob_clic_booster:
            datos.eventos.append(Evento(p.participant_id, "booster_clic", envio + timedelta(hours=azar.randint(1, 30))))

        # Asistencia a la sesión sincrónica, marcada por el facilitador (SUP-07).
        sesion_id = f"{cohorte.cohorte_id}-S{semana + 1:02d}"
        datos.asistencias.append(
            Asistencia(sesion_id, p.participant_id, activo and azar.random() < perfil.prob_asistencia)
        )

        if not activo:
            continue
        dias = azar.sample(range(7), azar.randint(*perfil.dias_activos_por_semana))
        for dia in sorted(dias):
            hora = datetime.combine(lunes + timedelta(days=dia), time(azar.randint(6, 21), azar.randint(0, 59)))
            datos.eventos.append(Evento(p.participant_id, "inicio_sesion", hora))
            # Como máximo un check-in al iniciar sesión por día (SUP-02); se puede omitir.
            datos.eventos.append(Evento(p.participant_id, "checkin_enviado", hora))
            if azar.random() < perfil.prob_responder_checkin:
                estres = max(1, min(5, estres + azar.choice((-1, 0, 0, 1))))
                datos.eventos.append(
                    Evento(p.participant_id, "checkin_respondido", hora + timedelta(minutes=1), valor=estres)
                )
            if azar.random() < perfil.prob_modulo:
                principio = PRINCIPIOS[semana % len(PRINCIPIOS)]
                datos.eventos.append(
                    Evento(p.participant_id, "modulo_completado", hora + timedelta(minutes=15), detalle=principio)
                )
            if azar.random() < perfil.prob_practica:
                datos.eventos.append(
                    Evento(
                        p.participant_id, "practica_hogar", hora + timedelta(hours=3), detalle=PRINCIPIOS[semana % 3]
                    )
                )
