from datetime import UTC, date, datetime, timedelta

import pytest

from crianzapp.calendario import dia_local, inicio_dia, instante_utc, lunes_local
from crianzapp.config import resolver_zona


def test_medianoche_y_frontera_de_semana_por_configuracion():
    instante = datetime(2026, 12, 7, 2, tzinfo=UTC)
    bogota = resolver_zona("America/Bogota")
    assert dia_local(instante, bogota) == date(2026, 12, 6)
    assert lunes_local(instante, bogota) == date(2026, 11, 30)
    assert lunes_local(instante, resolver_zona("UTC")) == date(2026, 12, 7)
    assert inicio_dia(date(2026, 12, 7), bogota) == datetime(2026, 12, 7, 5, tzinfo=UTC)


def test_dia_civil_no_dura_necesariamente_24_horas():
    zona = resolver_zona("Europe/Madrid")
    assert inicio_dia(date(2026, 3, 30), zona) - inicio_dia(date(2026, 3, 29), zona) == timedelta(hours=23)


def test_programacion_exige_desfase_si_hay_dos_instantes_o_ninguno():
    zona = resolver_zona("Europe/Madrid")
    for instante in (datetime(2026, 3, 29, 2, 30), datetime(2026, 10, 25, 2, 30)):
        with pytest.raises(ValueError, match="desfase horario"):
            instante_utc(instante, zona)
