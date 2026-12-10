from datetime import UTC, datetime, time

from crianzapp.application.escalamiento import Horario, aviso_escalamiento


def test_aviso_diferencia_registro_y_horario():
    horario = Horario(time(8), time(17), frozenset(range(5)))
    dentro = datetime(2026, 12, 2, 14, tzinfo=UTC)
    fuera = datetime(2026, 12, 2, 23, tzinfo=UTC)
    assert "no quedó registrada" in aviso_escalamiento(False, dentro, horario)
    assert "No hay horario" in aviso_escalamiento(True, dentro)
    assert "no confirma" in aviso_escalamiento(True, dentro, horario)
    assert "fuera del horario" in aviso_escalamiento(True, fuera, horario)
