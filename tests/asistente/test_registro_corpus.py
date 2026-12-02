"""M3: solo lo aprobado se indexa; retirar un documento hace que deje de recuperarse."""

import json

import pytest
from click.testing import CliRunner

from crianzapp.infrastructure.knowledge.registro import (
    NOMBRE_MANIFIESTO,
    CorpusAlterado,
    RegistroInvalido,
    reconstruir,
    sha256_de,
    verificar,
)

# Textos sintéticos (nada del corpus real, SUP-20), con relleno para que BM25 tenga IDF.
DOCS = {
    "aprobado.md": "# Hidratación\n\nOfrecer agua cada dos horas ayuda a la regulación del niño pequeño.",
    "retirado.md": "# Tiempo fuera\n\nEl tiempo fuera aislado en una silla de castigo con temporizador.",
    "pendiente.md": "# Rutinas\n\nLas rutinas nocturnas predecibles con cuento y canción ayudan a dormir.",
    "libre.md": "# Sin registrar\n\nUn documento que nadie registró sobre colores del arcoíris.",
    **{f"relleno{i}.md": f"# Relleno {i}\n\nTexto de relleno número {i} sobre otros temas." for i in range(6)},
}


def _corpus(tmp_path, estados=None):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for nombre, texto in DOCS.items():
        (corpus / nombre).write_text(texto, encoding="utf-8")
    estados = estados or {"aprobado.md": "aprobado", "retirado.md": "retirado", "pendiente.md": "pendiente"}
    estados = {**{f"relleno{i}.md": "aprobado" for i in range(6)}, **estados}
    _escribir(corpus, estados)
    return corpus


def _escribir(corpus, estados, sha=None):
    documentos = [
        {
            "archivo": nombre,
            "titulo": nombre,
            "version": "1",
            "sha256": (sha or {}).get(nombre, sha256_de(corpus / nombre)),
            "estado": estado,
            **({"aprobado_por": "investigadora", "aprobado_en": "2026-01-20"} if estado == "aprobado" else {}),
        }
        for nombre, estado in estados.items()
    ]
    (corpus / "registro.json").write_text(json.dumps({"version": 1, "documentos": documentos}), encoding="utf-8")


def _indexadas(base):
    # Lo que no está en el índice no puede recuperarse ni citarse. (Los umbrales de BM25
    # están calibrados con el corpus real, así que aquí no se usa buscar()).
    return {f.fuente for f in base.fragmentos}


def test_solo_lo_aprobado_se_indexa_y_queda_en_el_manifiesto(tmp_path):
    corpus = _corpus(tmp_path)

    base, manifiesto = reconstruir(corpus, tmp_path / "indice", usar_vectores=False)

    assert {f.fuente for f in base.fragmentos} == {"aprobado.md", *(f"relleno{i}.md" for i in range(6))}
    assert manifiesto["excluidos"] == {
        "retirados": ["retirado.md"],
        "pendientes": ["pendiente.md"],
        "sin_registrar": ["libre.md"],
    }
    assert json.loads((tmp_path / "indice" / NOMBRE_MANIFIESTO).read_text())["huella"] == manifiesto["huella"]


def test_retirar_un_documento_hace_que_deje_de_recuperarse(tmp_path):
    corpus = _corpus(tmp_path)
    antes, huella_antes = reconstruir(corpus, None, usar_vectores=False)
    assert "aprobado.md" in _indexadas(antes)

    _escribir(corpus, {"aprobado.md": "retirado"})
    despues, huella_despues = reconstruir(corpus, None, usar_vectores=False)

    assert "aprobado.md" not in _indexadas(despues)
    assert huella_antes["huella"] != huella_despues["huella"]


def test_reconstruir_es_reproducible(tmp_path):
    corpus = _corpus(tmp_path)

    _a, uno = reconstruir(corpus, None, usar_vectores=False)
    _b, dos = reconstruir(corpus, None, usar_vectores=False)

    assert uno["huella"] == dos["huella"] and uno["fragmentos"] == dos["fragmentos"]


def test_un_aprobado_modificado_detiene_la_reconstruccion(tmp_path):
    corpus = _corpus(tmp_path)
    (corpus / "aprobado.md").write_text("contenido cambiado sin volver a aprobar", encoding="utf-8")

    assert verificar(corpus).alterados == ["aprobado.md"]
    with pytest.raises(CorpusAlterado):
        reconstruir(corpus, None, usar_vectores=False)


@pytest.mark.parametrize(
    "documento",
    [
        {"archivo": "../fuera.md"},
        {"archivo": "/etc/passwd"},
        {"sha256": "no-es-hex"},
        {"estado": "publicado"},
        {"aprobado_por": None},
        {"extra": "campo"},
    ],
)
def test_registros_invalidos_se_rechazan(tmp_path, documento):
    corpus = tmp_path / "c"
    corpus.mkdir()
    base = {
        "archivo": "a.md",
        "titulo": "a",
        "version": "1",
        "sha256": "0" * 64,
        "estado": "aprobado",
        "aprobado_por": "x",
        "aprobado_en": "2026-01-20",
    }
    (corpus / "registro.json").write_text(json.dumps({"version": 1, "documentos": [{**base, **documento}]}))

    with pytest.raises(RegistroInvalido):
        verificar(corpus)


def test_comandos_flask_corpus(tmp_path):
    from flask import Flask

    from crianzapp.aplicacion import _registrar_comandos

    corpus = _corpus(tmp_path)
    app = Flask("crianzapp")
    _registrar_comandos(app)
    runner = CliRunner()

    verificado = runner.invoke(app.cli, ["corpus", "verificar", "--corpus", str(corpus)])
    reconstruido = runner.invoke(
        app.cli, ["corpus", "rebuild", "--corpus", str(corpus), "--indice", str(tmp_path / "i"), "--sin-vectores"]
    )
    (corpus / "aprobado.md").write_text("alterado", encoding="utf-8")
    fallido = runner.invoke(app.cli, ["corpus", "rebuild", "--corpus", str(corpus), "--indice", str(tmp_path / "i")])

    assert verificado.exit_code == 0 and "Aprobados: 7" in verificado.output
    assert reconstruido.exit_code == 0 and "7 documentos" in reconstruido.output
    assert fallido.exit_code != 0 and "aprobado.md" in fallido.output
