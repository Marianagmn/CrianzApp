"""S4: catálogo del programa (migración 0005), sembrado sintético y caracterización real."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError

import crianzapp.aplicacion
from crianzapp.infrastructure.db import base_de_datos
from crianzapp.infrastructure.db.programa import CatalogoProgramaPostgres
from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO, sembrar_programa, uuid_de

from .test_autorizacion import ONBOARDING, aprovisionar, consentimiento, put
from .test_identidad import ME, login, registrar
from .test_pantallas_identidad import accesibilidad


# Sin inyectar nada: el YAML entregado y CatalogoProgramaPostgres, como en producción.
# Se lee del módulo en cada llamada porque tests/app recarga crianzapp.aplicacion.
@pytest.fixture
def esquema_onboarding():
    return crianzapp.aplicacion.POR_DEFECTO


@pytest.fixture
def catalogo_programa():
    return crianzapp.aplicacion.POR_DEFECTO


def _contar(admin, tabla):
    with admin.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {tabla}")).scalar_one()  # noqa: S608  # nosec B608


def test_sembrar_dos_veces_deja_lo_mismo(identidad_app):
    _web, admin = identidad_app

    primero = sembrar_programa(admin, semilla=5, cohortes=2, semanas=4)
    segundo = sembrar_programa(admin, semilla=5, cohortes=2, semanas=4)

    assert primero == segundo == {"cohortes": 2, "sesiones": 8}
    assert _contar(admin, "program_cohort") == 2
    assert _contar(admin, "program_session") == 8


def test_el_catalogo_filtra_por_estudio_y_cohorte_y_ordena(identidad_app):
    web, admin = identidad_app
    sembrar_programa(admin, semilla=5, cohortes=2, semanas=4)
    catalogo = CatalogoProgramaPostgres(base_de_datos(web).motor)  # con el rol de la app
    cohorte = uuid_de("cohorte", "C-01")
    with admin.begin() as conn:
        conn.execute(
            text("UPDATE program_session SET published = false WHERE cohort_id = :c AND number = 4"), {"c": cohorte}
        )

    sesiones = catalogo.sesiones(ESTUDIO_SINTETICO, cohorte)

    assert [s.number for s in sesiones] == [1, 2, 3]  # la no publicada no aparece
    assert all(isinstance(s.id, UUID) for s in sesiones)
    assert catalogo.sesiones(uuid4(), cohorte) == []  # otra investigación no ve esta cohorte
    assert catalogo.sesiones(ESTUDIO_SINTETICO, uuid4()) == []


def test_el_rol_de_la_app_solo_lee_el_catalogo(identidad_app):
    web, admin = identidad_app
    sembrar_programa(admin, semilla=5, cohortes=1, semanas=1)

    with base_de_datos(web).motor.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM program_session")).scalar_one() == 1
        with pytest.raises(ProgrammingError):
            conn.execute(text("DELETE FROM program_session"))


@pytest.mark.parametrize(
    ("codigo", "semanas"),
    [
        ("X1", 12),  # código fuera del formato C-01
        ("C-02", 0),  # semanas fuera de 1..52
    ],
)
def test_la_migracion_rechaza_cohortes_invalidas(identidad_app, codigo, semanas):
    _web, admin = identidad_app

    with pytest.raises(IntegrityError), admin.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO program_cohort (id, study_id, code, starts_on, weeks) "
                "VALUES (gen_random_uuid(), gen_random_uuid(), :code, DATE '2026-01-05', :weeks)"
            ),
            {"code": codigo, "weeks": semanas},
        )


def test_cuidadora_vinculada_responde_con_el_esquema_entregado(identidad_app):
    web, admin = identidad_app
    sembrar_programa(admin, semilla=5, cohortes=1, semanas=2)
    client, email, _datos, _token = registrar(web, admin)
    assert login(client, email).status_code == 200
    account = UUID(client.get(ME).json["account_id"])
    aprovisionar(admin, account, ESTUDIO_SINTETICO, uuid_de("cohorte", "C-01"), uuid4())
    assert login(client, email).status_code == 200
    consentimiento(client, "service")
    esquema = web.extensions["crianzapp.esquema_onboarding"]
    respuestas = {campo: "prefiero_no_decir" for campo in esquema.campos}

    assert put(client, {"version": esquema.version, "answers": respuestas}).status_code == 404  # falta investigación
    consentimiento(client, "research")

    pagina = client.get("/caracterizacion")
    guardado = put(client, {"version": esquema.version, "answers": respuestas})

    assert pagina.status_code == 200
    assert accesibilidad.problemas(pagina.get_data(as_text=True)) == []
    assert pagina.headers["Cache-Control"] == "no-store"
    assert guardado.status_code == 204
    assert client.get(ONBOARDING).json["onboarding"] == {"version": esquema.version, "answers": respuestas}
    viejo = put(client, {"version": "otra-version", "answers": respuestas})
    assert viejo.status_code == 409
    assert viejo.json["error"]["code"] == "onboarding_version"
