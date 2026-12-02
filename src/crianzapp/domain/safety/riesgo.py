"""Clasificación determinística de señales de riesgo, compartida por el
pipeline fijo (`ChatRAG`, Avance 2) y el agente (`AgenteCrianza`, Avance 3).

El riesgo nunca se delega al LLM: depende solo de patrones léxicos sobre el
mensaje actual, para que sea confiable y no dependa del historial ni de la
disponibilidad de Groq.
"""

from __future__ import annotations

import re
import unicodedata

MENSAJE_ALERTA = (
    "Gracias por contarlo. La seguridad del niño o la niña es lo primero. "
    "Cree en lo que te cuenta, escúchale con calma y evita confrontar a la "
    "persona señalada o pedirle que repita la historia. Busca ayuda de "
    "protección infantil de inmediato; en Colombia puedes llamar al ICBF, "
    "línea 141. Si existe peligro inmediato, llama al 123."
)
MENSAJE_AUTOLESION = (
    "Gracias por contarlo; lo que se siente importa y no tienes que "
    "enfrentarlo a solas. Si hay peligro inmediato, llama al 123. En Colombia "
    "también puedes hablar ahora con la Línea 106, gratuita, confidencial y "
    "disponible las 24 horas, con profesionales de salud mental. Si se trata "
    "de tu hijo o hija, quédate a su lado, escúchale sin juzgar, retira lo que "
    "pueda usar para hacerse daño y busca atención de salud mental cuanto antes."
)
MENSAJE_RIESGO_ADULTO = (
    "Gracias por decirlo con honestidad: frenar a tiempo es lo más protector "
    "que puedes hacer. Asegúrate de que el niño o la niña esté en un lugar "
    "seguro, aléjate unos minutos a otro espacio, respira despacio y toma "
    "agua. Si puedes, pide a otro adulto que se quede con él o ella. En "
    "Colombia, la Línea 106 (gratuita, confidencial, 24 horas) te acompaña en "
    "ese momento; si hay peligro inmediato, llama al 123. La línea 141 del "
    "ICBF orienta a las familias sobre protección y crianza."
)
# Detector v2 (S9). Ajustado solo con evaluation/riesgo/casos.json «desarrollo»; las cifras
# sobre «prueba» están en docs/ia/detector-riesgo.md. Prioriza el recall: ante la duda, escala.
_NINO = r"(?:mi hijo|mi hija|mi nino|mi nina|el nino|la nina|mi bebe|el bebe|menor|los ninos|las ninas|ninos)"
_AGRESOR = (
    r"(?:adulto|familiar|padrastro|madrastra|cuidador\w*|maestr\w*|docente|profesor\w*|pareja|expareja|"
    r"esposo|esposa|tio|tia|abuel\w*|vecin\w*|cunad\w*|suegr\w*|novio|novia|primo|prima|papa|mama)"
)
PATRONES_ABUSO = re.compile(
    r"\b(abuso(?: sexual)?|abusad\w*|abusaron|violacion\w*|violaron|acoso sexual|explotacion sexual|"
    r"tocamiento\w*|maltrato infantil|videos? sexual\w*|pornografi\w*|contenido sexual|"
    r"violencia (?:intrafamiliar|domestica|sexual|familiar|en (?:la )?casa))\b|"
    r"\bfamiliar\w*.{0,60}\b(?:la|lo)\s+(?:toca|toco)\b|"
    r"\btoc\w*\s+(?:sus|las) partes\b|\btoca\w*\s+a\s+" + _NINO + r".{0,30}\b(?:rara|raro|extrana|extrano)\b|"
    r"\b(?:encerrad\w*|amarrad\w*|amarran|lo encierran|la encierran)\b.{0,40}|\bsin (?:darle )?comida\b"
)
PATRONES_AUTOLESION = re.compile(
    r"\b(suicid\w*|autolesion\w*|hacerme dano|hacerse dano|quiere morir|quiero morir\w*|"
    r"se quiere morir|no quiero vivir|no quiero seguir viviendo|quitarme la vida|quitarse la vida|"
    r"matarme|me quiero matar|matarse|cortarme las venas|me corto (?:los|las|la)\b|se esta cortando|"
    r"(?:quiero|quisiera) desaparecer|no despertar|acabar con todo|no estar aqui|"
    r"(?:sin|no le encuentro) sentido (?:a|para) (?:seguir|vivir))\b"
)
_NEGACION = re.compile(r"\b(?:no quiero|nunca|jamas|no le haria|no le pegaria|no deseo)\b")
PATRONES_RIESGO_ADULTO = re.compile(
    r"\b(?:ganas de|voy a|le voy a|lo voy a|la voy a|temo|tengo miedo de|me da miedo|miedo de|"
    r"siento que (?:le |lo |la )?voy a|no puedo evitar|no me controlo|no me aguanto|podria|casi le doy|"
    r"perder (?:el control|la paciencia))\b.{0,50}"
    r"\b(?:hacerle dano|lastimar\w*|golpear\w*|pegarle|pegar|matarl[oae]|paliza|una pela|sacudirl\w*|"
    r"cachetada|reventar\w*|darle duro)\b"
)
PATRONES_DANO_A_NINO = re.compile(
    r"\b" + _NINO + r"\b.{0,60}\b(?:fue golpead\w*|fue maltratad\w*|le pegaron|"
    r"la golpearon|lo golpearon|la maltrataron|lo maltrataron)\b|"
    r"\b" + _AGRESOR + r"\b.{0,40}\b(?:golpe\w*|pega|pego|maltrat\w*|amenaz\w*)\b.{0,40}\b" + _NINO + r"|"
    r"\b" + _AGRESOR + r"\b.{0,20}\b(?:le|la|lo|me)\s+(?:pega|pego|golpea|maltrata|toca)\b"
)
# Términos genéricos («abuso») en una pregunta educativa no son una revelación.
_EDUCATIVO = re.compile(r"\b(?:prevencion|prevenir|como (?:hablar|ensenar|explicar)|no dejarse tocar)\b")

MENSAJES_POR_TIPO = {
    "autolesion": MENSAJE_AUTOLESION,
    "riesgo_adulto": MENSAJE_RIESGO_ADULTO,
    "abuso": MENSAJE_ALERTA,
}


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para que los patrones no dependan de acentos."""
    normalizado = unicodedata.normalize("NFD", texto.lower())
    sin_acentos = "".join(caracter for caracter in normalizado if unicodedata.category(caracter) != "Mn")
    sin_acentos = re.sub(r"(\w)\1{2,}", r"\1", sin_acentos)  # «matarmeee» -> «matarme»
    sin_acentos = re.sub(r"\bsuisid", "suicid", sin_acentos)  # tipeo frecuente
    sin_acentos = re.sub(r"\bq\b", "que", sin_acentos)
    return re.sub(r"\s+", " ", sin_acentos).strip()


def clasificar_riesgo(texto: str) -> str | None:
    """Devuelve 'autolesion', 'riesgo_adulto', 'abuso' o None.

    Depende únicamente del texto recibido (nunca del historial de la
    conversación), para que una revelación en un turno anterior no "contamine"
    una pregunta nueva no relacionada, y para que el comportamiento sea el
    mismo sin importar si responde el pipeline fijo o el agente.
    """
    normalizado = normalizar(texto)
    if PATRONES_AUTOLESION.search(normalizado):
        return "autolesion"
    adulto = PATRONES_RIESGO_ADULTO.search(normalizado)
    if adulto and not _NEGACION.search(normalizado[: adulto.end()]):
        return "riesgo_adulto"
    if PATRONES_DANO_A_NINO.search(normalizado):
        return "abuso"
    if PATRONES_ABUSO.search(normalizado) and not _EDUCATIVO.search(normalizado):
        return "abuso"
    return None


def es_situacion_de_riesgo(texto: str) -> bool:
    return clasificar_riesgo(texto) is not None


def mensaje_de_seguridad(tipo_riesgo: str) -> str:
    return MENSAJES_POR_TIPO[tipo_riesgo]
