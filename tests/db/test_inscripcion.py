"""Inscripción, retiro, traslado y asignaciones del operador (0008), con PostgreSQL real.

Las operaciones se ejecutan con el rol `crianzapp_operador` (SET ROLE), que solo puede
ejecutar las funciones: así se prueba también el mínimo privilegio. El operador es una
cuenta registrada por la app con un grant `study_operator` creado por mantenimiento.
"""

import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, event, pool, text
from sqlalchemy.exc import DBAPIError

import crianzapp.aplicacion
from crianzapp.application.authorization.inscripcion import OperacionRechazada, Rechazo
from crianzapp.domain.authorization.modelo import Rol
from crianzapp.infrastructure.db.estudio import OperadorGrants
from crianzapp.infrastructure.db.inscripcion import OperadorPostgres
from crianzapp.sinteticos.contenido_ejemplo import sembrar_contenido
from crianzapp.sinteticos.sembrado import ESTUDIO_SINTETICO, sembrar_programa, uuid_de

from .test_autorizacion import ONBOARDING, PARTICIPANTS, consentimiento, put
from .test_identidad import ME, editar, login, registrar

SESIONES = "/api/v1/program/sessions"
C01, C02 = uuid_de("cohorte", "C-01"), uuid_de("cohorte", "C-02")


@pytest.fixture
def esquema_onboarding():
    return crianzapp.aplicacion.POR_DEFECTO


@pytest.fixture
def catalogo_programa():
    return crianzapp.aplicacion.POR_DEFECTO


def _motor_como(url, rol):
    motor = create_engine(url, poolclass=pool.NullPool)

    @event.listens_for(motor, "connect")
    def fijar_rol(raw, _record):
        with raw.cursor() as cursor:
            cursor.execute(f"SET ROLE {rol}")
        raw.commit()

    return motor


@pytest.fixture
def operacion(identidad_app, url_postgres, rol_operador):
    """(web, admin, servicio del operador, cuenta del operador) con el programa sintético sembrado."""
    web, admin = identidad_app
    sembrar_programa(admin, semilla=5, cohortes=2, semanas=2)
    _client, email, _, _ = registrar(web, admin)
    operador = _cuenta(admin, email)
    OperadorGrants(admin).asignar(
        operador, Rol.STUDY_OPERATOR, ESTUDIO_SINTETICO, None, None, datetime.now(UTC), None, "operations", uuid4()
    )
    motor = _motor_como(url_postgres, rol_operador)
    yield web, admin, OperadorPostgres(motor), operador
    motor.dispose()


def _cuenta(admin, email):
    with admin.connect() as conn:
        return conn.execute(text("SELECT id FROM identity_account WHERE email = :e"), {"e": email}).scalar_one()


def _contar(admin, tabla, **filtro):
    where = " AND ".join(f"{k} = :{k}" for k in filtro) or "true"
    with admin.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {tabla} WHERE {where}"), filtro).scalar_one()  # noqa: S608  # nosec B608


def _cuidadora(web, admin, servicio, operador, cohorte=C01):
    client, email, _, _ = registrar(web, admin)
    cuenta = servicio.cuenta(email, operador, ESTUDIO_SINTETICO, uuid4())
    inscripcion = servicio.inscribir(operador, cuenta, cohorte, uuid4())
    assert login(client, email).status_code == 200
    return client, email, cuenta, inscripcion.participant_id


def test_flujo_completo_registro_inscripcion_caracterizacion_catalogo_y_biblioteca(operacion):
    web, admin, servicio, operador = operacion
    sembrar_contenido(admin)
    client, email, _, _ = registrar(web, admin)  # registro y verificación por la API
    assert login(client, email).status_code == 200
    assert client.get(ONBOARDING).status_code == 404  # sin inscripción no hay recurso del estudio

    inscripcion = servicio.inscribir(
        operador, servicio.cuenta(email, operador, ESTUDIO_SINTETICO, uuid4()), C01, uuid4()
    )

    assert inscripcion.creada
    assert client.get(ME).status_code == 401  # el cambio de privilegios revocó la sesión
    assert login(client, email).status_code == 200
    consentimiento(client, "service")
    consentimiento(client, "research")
    esquema = web.extensions["crianzapp.esquema_onboarding"]
    respuestas = {campo: "prefiero_no_decir" for campo in esquema.campos}
    assert put(client, {"version": esquema.version, "answers": respuestas}).status_code == 204
    assert client.get(ONBOARDING).json["onboarding"]["answers"] == respuestas
    sesiones = client.get(SESIONES)
    assert sesiones.status_code == 200 and len(sesiones.json["sessions"]) == 2
    assert client.get("/biblioteca").status_code == 200


def test_inscribir_crea_todo_en_una_transaccion_y_audita(operacion):
    web, admin, servicio, operador = operacion
    _client, _email, cuenta, participante = _cuidadora(web, admin, servicio, operador)

    assert participante != cuenta  # seudónimo aleatorio, no la cuenta
    assert _contar(admin, "study_participant", id=participante) == 1
    assert _contar(admin, "identity_study_link", account_id=cuenta, participant_id=participante) == 1
    assert _contar(admin, "study_membership", participant_id=participante, start_reason="enrollment") == 1
    assert _contar(admin, "role_grant", account_id=cuenta, role="caregiver", participant_id=participante) == 1
    assert _contar(admin, "audit_event", action="enroll", object_id=participante, actor_id=operador) == 1


def test_inscribir_es_idempotente_y_la_concurrencia_no_duplica(operacion):
    web, admin, servicio, operador = operacion
    _client, email, _, _ = registrar(web, admin)
    cuenta = servicio.cuenta(email, operador, ESTUDIO_SINTETICO, uuid4())

    with ThreadPoolExecutor(max_workers=6) as hilos:
        resultados = list(hilos.map(lambda _: servicio.inscribir(operador, cuenta, C01, uuid4()), range(6)))

    assert len({r.participant_id for r in resultados}) == 1
    assert sum(r.creada for r in resultados) == 1
    assert _contar(admin, "study_participant") == 1
    assert _contar(admin, "role_grant", account_id=cuenta, role="caregiver") == 1


@pytest.mark.parametrize(
    ("preparar", "motivo"),
    [
        ("UPDATE identity_account SET verified_at = NULL WHERE id = :id", Rechazo.CUENTA_NO_ELEGIBLE),
        ("UPDATE identity_account SET active = false WHERE id = :id", Rechazo.CUENTA_NO_ELEGIBLE),
    ],
)
def test_cuentas_no_elegibles_no_dejan_rastro(operacion, preparar, motivo):
    web, admin, servicio, operador = operacion
    _client, email, _, _ = registrar(web, admin)
    cuenta = servicio.cuenta(email, operador, ESTUDIO_SINTETICO, uuid4())
    editar(admin, preparar, id=cuenta)

    with pytest.raises(OperacionRechazada) as error:
        servicio.inscribir(operador, cuenta, C01, uuid4())

    assert error.value.motivo is motivo
    assert _contar(admin, "study_participant") == 0 and _contar(admin, "identity_study_link") == 0
    assert _contar(admin, "audit_event", action="enroll") == 0


def test_cohorte_inexistente_y_cuenta_ya_inscrita_en_otra_cohorte(operacion):
    web, admin, servicio, operador = operacion
    _client, _email, cuenta, _participante = _cuidadora(web, admin, servicio, operador)

    with pytest.raises(OperacionRechazada) as inexistente:
        servicio.inscribir(operador, cuenta, uuid4(), uuid4())
    with pytest.raises(OperacionRechazada) as otra:
        servicio.inscribir(operador, cuenta, C02, uuid4())

    assert inexistente.value.motivo is Rechazo.COHORTE_INEXISTENTE
    assert otra.value.motivo is Rechazo.YA_INSCRITA  # cambiar de cohorte es un traslado
    assert _contar(admin, "study_participant") == 1


def test_sin_grant_de_operador_o_de_otro_estudio_se_rechaza(operacion):
    web, admin, servicio, operador = operacion
    _c, email_otro, _, _ = registrar(web, admin)
    otro = servicio.cuenta(email_otro, operador, ESTUDIO_SINTETICO, uuid4())
    _c, email_cuidadora, _, _ = registrar(web, admin)
    cuenta = servicio.cuenta(email_cuidadora, operador, ESTUDIO_SINTETICO, uuid4())

    with pytest.raises(OperacionRechazada) as sin_grant:
        servicio.inscribir(otro, cuenta, C01, uuid4())
    OperadorGrants(admin).asignar(
        otro, Rol.STUDY_OPERATOR, uuid4(), None, None, datetime.now(UTC), None, "operations", uuid4()
    )
    with pytest.raises(OperacionRechazada) as otro_estudio:
        servicio.inscribir(otro, cuenta, C01, uuid4())

    assert sin_grant.value.motivo is otro_estudio.value.motivo is Rechazo.OPERADOR_NO_AUTORIZADO
    assert _contar(admin, "study_participant") == 0


def test_una_cuenta_del_equipo_no_se_inscribe(operacion):
    _web, _admin, servicio, operador = operacion

    with pytest.raises(OperacionRechazada) as error:
        servicio.inscribir(operador, operador, C01, uuid4())

    assert error.value.motivo is Rechazo.CUENTA_DEL_EQUIPO


def test_el_operador_solo_ejecuta_funciones_y_la_app_no_puede_inscribir(operacion, url_postgres, rol_app):
    _web, _admin, servicio, operador = operacion
    for sql in (
        "SELECT count(*) FROM study_participant",
        "SELECT count(*) FROM identity_study_link",
        "INSERT INTO role_grant (id, account_id, role, starts_at, reason_code) "
        "VALUES (gen_random_uuid(), gen_random_uuid(), 'technical_admin', now(), 'operations')",
    ):
        with pytest.raises(DBAPIError), servicio.engine.begin() as conn:
            conn.execute(text(sql))
    app = _motor_como(url_postgres, rol_app)
    with pytest.raises(DBAPIError), app.begin() as conn:
        conn.execute(
            text("SELECT * FROM study_enroll(:o, :o, :c, :o)"),
            {"o": operador, "c": C01},
        )
    app.dispose()


def test_retirar_desactiva_revoca_y_conserva_las_respuestas(operacion):
    web, admin, servicio, operador = operacion
    client, email, cuenta, participante = _cuidadora(web, admin, servicio, operador)
    consentimiento(client, "service")
    consentimiento(client, "research")
    esquema = web.extensions["crianzapp.esquema_onboarding"]
    put(client, {"version": esquema.version, "answers": {c: "prefiero_no_decir" for c in esquema.campos}})

    assert servicio.retirar(operador, participante, uuid4()) is True
    assert servicio.retirar(operador, participante, uuid4()) is False  # idempotente

    assert client.get(ME).status_code == 401  # sesión revocada
    assert login(client, email).status_code == 200  # la cuenta sigue existiendo
    assert client.get(ONBOARDING).status_code == 404
    assert client.get(SESIONES).status_code == 404
    assert _contar(admin, "study_onboarding", participant_id=participante) == 1  # no se borra (D7)
    assert _contar(admin, "role_grant", account_id=cuenta, role="caregiver") == 1
    with admin.connect() as conn:
        fila = conn.execute(
            text(
                "SELECT p.active, p.withdrawn_at IS NOT NULL AS retirado, m.end_reason, "
                "g.revoked_at IS NOT NULL AS rev "
                "FROM study_participant p JOIN study_membership m ON m.participant_id = p.id "
                "JOIN role_grant g ON g.participant_id = p.id WHERE p.id = :p"
            ),
            {"p": participante},
        ).one()
    assert (fila.active, fila.retirado, fila.end_reason, fila.rev) == (False, True, "withdrawal", True)
    with pytest.raises(OperacionRechazada) as error:
        servicio.trasladar(operador, participante, C02, uuid4())
    assert error.value.motivo is Rechazo.PARTICIPANTE_RETIRADO


def test_trasladar_conserva_el_seudonimo_y_corta_los_accesos_anteriores(operacion):
    web, admin, servicio, operador = operacion
    client, email, cuenta, participante = _cuidadora(web, admin, servicio, operador)
    facilitadora, email_f, _, _ = registrar(web, admin)
    cuenta_f = servicio.cuenta(email_f, operador, ESTUDIO_SINTETICO, uuid4())
    servicio.asignar_facilitador(operador, cuenta_f, C01, participante, uuid4())
    assert login(facilitadora, email_f).status_code == 200
    for c in (client,):
        consentimiento(c, "service")
        consentimiento(c, "research")
    assert facilitadora.get(PARTICIPANTS + str(participante)).status_code == 200

    assert servicio.trasladar(operador, participante, C02, uuid4()) is True
    assert servicio.trasladar(operador, participante, C02, uuid4()) is False

    assert facilitadora.get(ME).status_code == 401  # su asignación terminó: sesión revocada
    assert login(facilitadora, email_f).status_code == 200
    assert facilitadora.get(PARTICIPANTS + str(participante)).status_code == 404
    assert login(client, email).status_code == 200
    assert client.get(ONBOARDING).status_code == 200  # mismo seudónimo, nueva cohorte
    with admin.connect() as conn:
        historia = conn.execute(
            text(
                "SELECT cohort_id, start_reason, end_reason FROM study_membership "
                "WHERE participant_id = :p ORDER BY started_at"
            ),
            {"p": participante},
        ).all()
        vigentes = (
            conn.execute(
                text("SELECT cohort_id FROM role_grant WHERE participant_id = :p AND revoked_at IS NULL"),
                {"p": participante},
            )
            .scalars()
            .all()
        )
    assert historia == [(C01, "enrollment", "transfer"), (C02, "transfer", None)]
    assert vigentes == [C02]  # solo el nuevo grant de cuidadora
    assert _contar(admin, "identity_study_link", account_id=cuenta, participant_id=participante) == 1


def test_facilitador_de_cohorte_no_obtiene_acceso_individual(operacion):
    web, admin, servicio, operador = operacion
    client, _email, _cuenta, participante = _cuidadora(web, admin, servicio, operador)
    consentimiento(client, "service")
    consentimiento(client, "research")
    facilitadora, email_f, _, _ = registrar(web, admin)
    cuenta_f = servicio.cuenta(email_f, operador, ESTUDIO_SINTETICO, uuid4())

    grant = servicio.asignar_facilitador(operador, cuenta_f, C01, None, uuid4())
    assert servicio.asignar_facilitador(operador, cuenta_f, C01, None, uuid4()) == grant  # idempotente
    assert login(facilitadora, email_f).status_code == 200

    assert facilitadora.get(PARTICIPANTS + str(participante)).status_code == 404  # D3: solo agregados
    individual = servicio.asignar_facilitador(operador, cuenta_f, C01, participante, uuid4())
    assert login(facilitadora, email_f).status_code == 200
    assert facilitadora.get(PARTICIPANTS + str(participante)).status_code == 200

    assert servicio.revocar_grant(operador, individual, uuid4()) is True
    assert facilitadora.get(ME).status_code == 401
    assert login(facilitadora, email_f).status_code == 200
    assert facilitadora.get(PARTICIPANTS + str(participante)).status_code == 404


def test_asignaciones_invalidas(operacion):
    web, admin, servicio, operador = operacion
    _client, _email, cuenta, participante = _cuidadora(web, admin, servicio, operador)
    _c, email_f, _, _ = registrar(web, admin)
    cuenta_f = servicio.cuenta(email_f, operador, ESTUDIO_SINTETICO, uuid4())

    casos = [
        (lambda: servicio.asignar_facilitador(operador, cuenta_f, C02, participante, uuid4()), "fuera"),
        (lambda: servicio.asignar_facilitador(operador, cuenta, C01, None, uuid4()), "participante"),
    ]
    motivos = []
    for llamar, _ in casos:
        with pytest.raises(OperacionRechazada) as error:
            llamar()
        motivos.append(error.value.motivo)
    with admin.connect() as conn:
        cuidador = conn.execute(
            text("SELECT id FROM role_grant WHERE account_id = :a AND role = 'caregiver'"), {"a": cuenta}
        ).scalar_one()
    with pytest.raises(OperacionRechazada) as no_revocable:
        servicio.revocar_grant(operador, cuidador, uuid4())

    assert motivos == [Rechazo.PARTICIPANTE_FUERA_DE_COHORTE, Rechazo.CUENTA_PARTICIPANTE]
    assert no_revocable.value.motivo is Rechazo.GRANT_NO_REVOCABLE


def test_un_grant_de_participante_exige_la_cohorte_vigente(operacion):
    web, admin, servicio, operador = operacion
    _client, _email, cuenta, participante = _cuidadora(web, admin, servicio, operador)

    with pytest.raises(DBAPIError):
        OperadorGrants(admin).asignar(
            cuenta,
            Rol.FACILITATOR,
            ESTUDIO_SINTETICO,
            C02,
            participante,
            datetime.now(UTC),
            None,
            "assignment",
            uuid4(),
        )


def test_fk_de_cohorte_en_participante(identidad_app):
    _web, admin = identidad_app

    with pytest.raises(DBAPIError), admin.begin() as conn:
        conn.execute(
            text("INSERT INTO study_participant (id, study_id, cohort_id) VALUES (:p, :s, :c)"),
            {"p": uuid4(), "s": uuid4(), "c": uuid4()},
        )


def test_correo_desconocido(operacion):
    _web, _admin, servicio, operador = operacion

    with pytest.raises(OperacionRechazada) as error:
        servicio.cuenta("nadie@example.com", operador, ESTUDIO_SINTETICO, uuid4())

    assert error.value.motivo is Rechazo.CUENTA_INEXISTENTE
    assert isinstance(UUID(int=0), UUID)


def test_comandos_del_operador(operacion, url_postgres, monkeypatch):
    web, admin, _servicio, _operador = operacion
    _c, email_op, _, _ = registrar(web, admin)
    client, email, _, _ = registrar(web, admin)
    id_op = str(_cuenta(admin, email_op))
    monkeypatch.setenv("CRIANZAPP_OPERADOR_DATABASE_URL", url_postgres)
    monkeypatch.setenv("CRIANZAPP_MANTENIMIENTO_DATABASE_URL", url_postgres)
    runner = web.test_cli_runner()

    sin_grant = runner.invoke(args=["estudio", "inscribir", email, "--cohorte", "C-01", "--operador", id_op])
    autorizar = runner.invoke(args=["estudio", "autorizar-operador", email_op, "--estudio", str(ESTUDIO_SINTETICO)])
    inscribir = runner.invoke(args=["estudio", "inscribir", email, "--cohorte", "C-01", "--operador", id_op])
    otra_vez = runner.invoke(args=["estudio", "inscribir", email, "--cohorte", "C-01", "--operador", id_op])
    participante = inscribir.output.rsplit(" ", 1)[1].strip()
    trasladar = runner.invoke(args=["estudio", "trasladar", participante, "--cohorte", "C-02", "--operador", id_op])
    retirar = runner.invoke(args=["estudio", "retirar", participante, "--operador", id_op])

    assert sin_grant.exit_code == 1 and "cuenta_inexistente" in sin_grant.output
    assert autorizar.exit_code == 0, autorizar.output
    assert inscribir.exit_code == 0 and "inscrita" in inscribir.output
    assert otra_vez.exit_code == 0 and "ya estaba inscrita" in otra_vez.output
    assert trasladar.exit_code == 0 and retirar.exit_code == 0
    assert login(client, email).status_code == 200
    assert client.get(ONBOARDING).status_code == 404  # retirado


def test_comandos_bloqueados_fuera_de_datos_sinteticos(monkeypatch):
    from dataclasses import replace

    from crianzapp import create_app
    from crianzapp.config import Entorno, cargar_configuracion

    base = cargar_configuracion(
        {
            "CRIANZAPP_ENTORNO": "pruebas",
            "SECRET_KEY": secrets.token_hex(32),
            "DATABASE_URL": "postgresql://u:sintetica@127.0.0.1:1/crianzapp_pruebas",
        }
    )
    monkeypatch.setenv("CRIANZAPP_OPERADOR_DATABASE_URL", "postgresql://u:sintetica@127.0.0.1:1/crianzapp_pruebas")
    for entorno in (Entorno.STAGING, Entorno.PRODUCCION):
        app = create_app(replace(base, entorno=entorno))
        salida = app.test_cli_runner().invoke(
            args=["estudio", "inscribir", "a@example.com", "--cohorte", "C-01", "--operador", str(uuid4())]
        )
        assert salida.exit_code == 1 and "solo está habilitada con datos sintéticos" in salida.output


def test_resolucion_del_operador_se_audita_y_exige_alcance(operacion):
    web, admin, servicio, operador = operacion
    _, email, _, _ = registrar(web, admin)
    bien, mal = uuid4(), uuid4()
    assert servicio.cuenta(email, operador, ESTUDIO_SINTETICO, bien) == _cuenta(admin, email)
    with pytest.raises(OperacionRechazada):
        servicio.cuenta(email, operador, uuid4(), mal)
    with pytest.raises(DBAPIError), servicio.engine.begin() as conn:
        conn.execute(text("SELECT study_account_id(:email)"), {"email": email})
    with admin.connect() as conn:
        eventos = conn.execute(
            text("""
                SELECT request_id, outcome, object_id
                FROM audit_event WHERE action = 'account_lookup' AND request_id IN (:bien, :mal)
            """),
            {"bien": bien, "mal": mal},
        )
        assert {tuple(e) for e in eventos} == {(bien, "success", None), (mal, "denied", None)}


def test_retiro_impide_reinscribir_y_editar_alcance_incoherente(operacion):
    web, admin, servicio, operador = operacion
    _, _, cuenta, participante = _cuidadora(web, admin, servicio, operador)
    with pytest.raises(DBAPIError, match="alcance_incoherente"), admin.begin() as conn:
        conn.execute(
            text("UPDATE role_grant SET cohort_id = :c WHERE participant_id = :p"),
            {"c": C02, "p": participante},
        )
    assert servicio.retirar(operador, participante, uuid4())
    with pytest.raises(OperacionRechazada) as error:
        servicio.inscribir(operador, cuenta, C01, uuid4())
    assert error.value.motivo is Rechazo.YA_INSCRITA
    assert _contar(admin, "study_participant", id=participante, active=False) == 1
