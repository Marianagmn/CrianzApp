"""Métricas de adherencia del tablero, como funciones puras (S8).

Las definiciones (numerador, denominador y ventana) están en
docs/datos/metricas-adherencia.md; aquí se implementan tal cual. Reciben eventos
con seudónimos (nunca identidad) y devuelven series listas para graficar.

La supresión de celdas pequeñas (k = 5) se aplica antes de mostrar cualquier
agregado. La autorización por cohorte y la vista individual son de Julián.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Protocol

K_MINIMO = 5
ACTIVOS = frozenset({"inicio_sesion", "modulo_abierto", "modulo_completado", "checkin_respondido", "practica_hogar"})


@dataclass(frozen=True)
class Evento:
    participante: str
    tipo: str
    momento: datetime
    valor: int | None = None


@dataclass(frozen=True)
class TurnoIA:
    """Un AssistantTurn sin texto (ADR-005): lo único que el tablero ve del chat."""

    participante: str
    momento: datetime
    modo: str  # agent | no_evidence | safety | no_llm
    principio: str | None
    abstencion: bool
    escalado: bool


@dataclass(frozen=True)
class DatosCohorte:
    cohorte: str
    inicio: date
    semanas: int
    participantes: tuple[str, ...]
    eventos: tuple[Evento, ...]
    sesiones_programadas: int = 0
    asistencias: Mapping[str, int] = field(default_factory=dict)  # participante -> sesiones asistidas
    modulos_en_ruta: int = 0
    turnos: tuple[TurnoIA, ...] = ()
    sentimientos: tuple[str, ...] = ()  # etiquetas del micro-feedback (RC-21.5), nunca el texto


class FuenteTablero(Protocol):
    def cohortes(self) -> Sequence[str]: ...

    def datos(self, cohorte: str, hasta: date) -> DatosCohorte: ...


@dataclass(frozen=True)
class PuntoSemana:
    semana: int
    dias_activos_pct: float | None  # RC-19.2a: promedio de días activos ÷ 7, en %
    respuesta_checkin_pct: float | None  # RC-19.1
    n: int  # participantes con datos esa semana
    suprimido: bool


def semana_de(inicio: date, dia: date) -> int:
    return (dia - inicio).days // 7 + 1


def serie_semanal(datos: DatosCohorte, k: int = K_MINIMO, hasta: date | None = None) -> list[PuntoSemana]:
    """Solo semanas **completas** hasta `hasta`: una semana en curso subcontaría los días activos,
    y las futuras no son 0 %, aún no existen."""
    activos: dict[int, dict[str, set[date]]] = defaultdict(lambda: defaultdict(set))
    enviados: Counter[int] = Counter()
    respondidos: Counter[int] = Counter()
    for e in datos.eventos:
        semana = semana_de(datos.inicio, e.momento.date())
        if not 1 <= semana <= datos.semanas:
            continue
        if e.tipo in ACTIVOS:
            activos[semana][e.participante].add(e.momento.date())
        if e.tipo == "checkin_enviado":
            enviados[semana] += 1
        elif e.tipo == "checkin_respondido":
            respondidos[semana] += 1
    n = len(datos.participantes)
    suprimido = n < k
    puntos = []
    completas = ((hasta - datos.inicio).days + 1) // 7 if hasta is not None else datos.semanas
    ultima = min(datos.semanas, max(completas, 0))
    for semana in range(1, ultima + 1):
        if suprimido:
            puntos.append(PuntoSemana(semana, None, None, n, True))
            continue
        dias = sum(len(activos[semana].get(p, ())) for p in datos.participantes)
        tasa = 100 * respondidos[semana] / enviados[semana] if enviados[semana] else None
        puntos.append(
            PuntoSemana(semana, round(100 * dias / (7 * n), 1), round(tasa, 1) if tasa is not None else None, n, False)
        )
    return puntos


@dataclass(frozen=True)
class Calor:
    dias: tuple[date, ...]
    filas: tuple[tuple[str, tuple[int, ...]], ...]  # (seudónimo, eventos activos por día)


def mapa_de_calor(datos: DatosCohorte, hasta: date, dias: int = 28) -> Calor:
    """Vista individual por seudónimo: solo para el facilitador asignado (RF-15, autorización de Julián)."""
    rango = tuple(hasta - timedelta(days=dias - 1 - i) for i in range(dias))
    conteo: Counter[tuple[str, date]] = Counter(
        (e.participante, e.momento.date()) for e in datos.eventos if e.tipo in ACTIVOS
    )
    filas = tuple((p, tuple(conteo[p, d] for d in rango)) for p in sorted(datos.participantes))
    return Calor(rango, filas)


@dataclass(frozen=True)
class Escalon:
    etiqueta: str
    personas: int | None  # None = suprimido
    pct: float | None


def embudo_completitud(datos: DatosCohorte, k: int = K_MINIMO) -> list[Escalon]:
    """RC-19.3: cuántas personas completaron al menos 1, 2, … módulos de la ruta."""
    por_persona = Counter(e.participante for e in datos.eventos if e.tipo == "modulo_completado")
    n = len(datos.participantes)
    tope = max(datos.modulos_en_ruta, 1)
    escalones = [Escalon("Inscritas", n if n >= k else None, 100.0 if n >= k else None)]
    for minimo in _cortes(tope):
        cuenta = sum(1 for p in datos.participantes if min(por_persona[p], tope) >= minimo)
        visible = n >= k and (cuenta == 0 or cuenta >= k)
        etiqueta = f"Completaron {minimo} o más" if minimo < tope else f"Completaron los {tope}"
        escalones.append(
            Escalon(etiqueta, cuenta if visible else None, round(100 * cuenta / n, 1) if visible else None)
        )
    return escalones


def _cortes(tope: int) -> list[int]:
    if tope <= 4:
        return list(range(1, tope + 1))
    return sorted({1, tope // 4 or 1, tope // 2, (3 * tope) // 4, tope})


BANDAS_ESTRES = (("Bajo (1–2)", frozenset({1, 2})), ("Medio (3)", frozenset({3})), ("Alto (4–5)", frozenset({4, 5})))


@dataclass(frozen=True)
class Barra:
    etiqueta: str
    cuenta: int | None  # None = suprimido (de 1 a k-1 personas)


def distribucion_estres(datos: DatosCohorte, k: int = K_MINIMO) -> list[Barra]:
    """Último check-in de estrés de cada persona, en tres bandas (SUP-03: alto = 4 o 5).

    Se agrupa en bandas y no en los 5 niveles porque, con cohortes de 12 a 20 personas,
    casi todos los niveles quedarían por debajo de k y se ocultarían.
    """
    ultimo: dict[str, tuple[datetime, int]] = {}
    for e in datos.eventos:
        if e.tipo == "checkin_respondido" and e.valor is not None:
            if e.participante not in ultimo or e.momento > ultimo[e.participante][0]:
                ultimo[e.participante] = (e.momento, e.valor)
    valores = [valor for _, valor in ultimo.values()]
    return [Barra(etiqueta, suprimir(sum(v in banda for v in valores), k)) for etiqueta, banda in BANDAS_ESTRES]


def suprimir(cuenta: int, k: int = K_MINIMO) -> int | None:
    """Supresión de celdas pequeñas: 0 se muestra; de 1 a k-1 no (podría identificar a alguien)."""
    return cuenta if cuenta == 0 or cuenta >= k else None


@dataclass(frozen=True)
class Resumen:
    participantes: int
    asistencia_pct: float | None  # RC-20.1
    completitud_pct: float | None  # RC-19.3 promedio
    boosters_pct: float | None = None  # RC-19.4: clics ÷ boosters enviados


def resumen(datos: DatosCohorte, k: int = K_MINIMO) -> Resumen:
    n = len(datos.participantes)
    if n < k:
        return Resumen(n, None, None)
    asistencia = (
        round(100 * sum(datos.asistencias.values()) / (n * datos.sesiones_programadas), 1)
        if datos.sesiones_programadas
        else None
    )
    por_persona = Counter(e.participante for e in datos.eventos if e.tipo == "modulo_completado")
    completitud = (
        round(
            100
            * sum(min(por_persona[p], datos.modulos_en_ruta) for p in datos.participantes)
            / (n * datos.modulos_en_ruta),
            1,
        )
        if datos.modulos_en_ruta
        else None
    )
    enviados = sum(e.tipo == "booster_enviado" for e in datos.eventos)
    clics = sum(e.tipo == "booster_clic" for e in datos.eventos)
    boosters = round(100 * clics / enviados, 1) if enviados else None
    return Resumen(n, asistencia, completitud, boosters)


def eventos_de(registros: Iterable[tuple[str, str, datetime, int | None]]) -> tuple[Evento, ...]:
    return tuple(Evento(*r) for r in registros)


@dataclass(frozen=True)
class MotorIA:
    turnos: int
    por_principio: tuple[Barra, ...]  # RC-22.1
    escalamiento_pct: float | None  # RC-22.2 (solo turnos del chat; los check-ins se suman con SafetySignal, S9)
    autonomia_pct: float | None  # RC-22.3


NOMBRES_PRINCIPIO = (("conexion", "Conexión"), ("empoderamiento", "Empoderamiento"), ("correccion", "Corrección"))


def motor_ia(datos: DatosCohorte, k: int = K_MINIMO) -> MotorIA:
    """RC-22: consultas por principio, tasa de escalamiento y autonomía de la IA.

    Autonomía = turnos respondidos por el agente sin abstención ni escalado ÷ turnos con modelo
    (se excluye `no_llm`). Si la cohorte tiene menos de k personas, todo se oculta.
    """
    validos = [t for t in datos.turnos if t.modo != "no_llm"]
    principios = Counter(t.principio for t in validos if t.principio)
    if len(datos.participantes) < k or not validos:
        ocultas = tuple(Barra(nombre, None) for _, nombre in NOMBRES_PRINCIPIO)
        return MotorIA(len(validos) if len(datos.participantes) >= k else 0, ocultas, None, None)
    escalados = sum(t.escalado for t in validos)
    autonomos = sum(t.modo == "agent" and not t.abstencion and not t.escalado for t in validos)
    return MotorIA(
        turnos=len(validos),
        por_principio=tuple(Barra(nombre, suprimir(principios[clave], k)) for clave, nombre in NOMBRES_PRINCIPIO),
        escalamiento_pct=round(100 * escalados / len(validos), 1),
        autonomia_pct=round(100 * autonomos / len(validos), 1),
    )


SENTIMIENTOS = (("positivo", "Positivo"), ("neutral", "Neutral"), ("negativo", "Negativo"))


def distribucion_sentimiento(datos: DatosCohorte, k: int = K_MINIMO) -> list[Barra]:
    """RC-21.5: comentarios por sentimiento, solo agregados; un grupo de 1 a k-1 se oculta."""
    conteo = Counter(datos.sentimientos)
    if len(datos.participantes) < k:
        return [Barra(nombre, None) for _, nombre in SENTIMIENTOS]
    return [Barra(nombre, suprimir(conteo[clave], k)) for clave, nombre in SENTIMIENTOS]
