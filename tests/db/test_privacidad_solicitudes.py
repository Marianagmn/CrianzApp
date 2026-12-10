"""RF-20 en la demo: vínculo al titular, autenticación, remisión y auditoría."""

from sqlalchemy import text

from .test_identidad import csrf, login, registrar

RUTA = "/mi-cuenta/privacidad"


def test_solicitud_propia_y_remision_sin_borrado(identidad_app, url_postgres, monkeypatch):
    app, admin = identidad_app
    titular, correo, _, _ = registrar(app, admin)
    otra, correo_otro, _, _ = registrar(app, admin)
    assert app.test_client().get(RUTA).status_code == 401
    assert login(titular, correo).status_code == login(otra, correo_otro).status_code == 200
    assert titular.post(RUTA, data={"tipo": "supresion"}).status_code == 400
    assert titular.post(RUTA, data={"tipo": "texto", "csrf_token": csrf(titular)}).status_code == 400
    for _ in range(2):
        assert titular.post(RUTA, data={"tipo": "supresion", "csrf_token": csrf(titular)}).status_code == 303
    with admin.connect() as conn:
        ticket = conn.execute(text("SELECT id FROM privacy_request")).scalar_one()
        responsable = conn.execute(
            text("SELECT id FROM identity_account WHERE email = :correo"), {"correo": correo_otro}
        ).scalar_one()
    assert str(ticket) in titular.get(RUTA).get_data(as_text=True)
    assert str(ticket) not in otra.get(RUTA).get_data(as_text=True)

    monkeypatch.setenv("CRIANZAPP_MANTENIMIENTO_DATABASE_URL", url_postgres)
    res = app.test_cli_runner().invoke(
        args=["estudio", "remitir-solicitud-privacidad", str(ticket), "--responsable", str(responsable)]
    )
    assert res.exit_code == 0, res.output
    assert "Remitida a revisión" in titular.get(RUTA).get_data(as_text=True)
    assert titular.get("/api/v1/me").status_code == 200
    with admin.connect() as conn:
        assert conn.execute(
            text("SELECT action FROM audit_event WHERE object_id = :id ORDER BY occurred_at"), {"id": ticket}
        ).scalars().all() == ["privacy_request", "privacy_refer"]
