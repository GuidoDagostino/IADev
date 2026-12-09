"""Tests del RAG. Usan el modelo de embeddings real, pero NO llaman a Groq."""

import pytest

import app
from rag import (
    MENSAJES_DE_HISTORIAL,
    BuscadorSemantico,
    Resultado,
    armar_mensajes,
    armar_system_prompt,
    cargar_chunks,
    preguntar_al_llm,
)


@pytest.fixture(scope="module")
def buscador() -> BuscadorSemantico:
    return BuscadorSemantico(cargar_chunks())


# ---------- chunking ----------

def test_cargar_chunks_divide_por_separador(tmp_path):
    archivo = tmp_path / "doc.md"
    archivo.write_text("uno\n---\n  dos  \n---\n\n---\ntres", encoding="utf-8")
    assert cargar_chunks(archivo) == ["uno", "dos", "tres"]


def test_cargar_chunks_documento_vacio(tmp_path):
    archivo = tmp_path / "vacio.md"
    archivo.write_text("---\n---", encoding="utf-8")
    with pytest.raises(ValueError):
        cargar_chunks(archivo)


def test_faq_tiene_chunks():
    assert len(cargar_chunks()) >= 10


# ---------- búsqueda semántica ----------

@pytest.mark.parametrize(
    "pregunta, palabra_esperada",
    [
        ("¿A qué hora abren?", "horario"),
        ("¿Me la traen a casa?", "delivery"),
        ("Soy celíaco", "TACC"),
        ("¿Puedo pagar con tarjeta?", "pago"),
        ("¿Dónde están ubicados?", "dirección"),
        ("¿Puedo ir con mi perro?", "mascotas"),
    ],
)
def test_buscar_encuentra_el_chunk_correcto(buscador, pregunta, palabra_esperada):
    resultados = buscador.buscar(pregunta)
    assert resultados, f"No encontró nada para: {pregunta}"
    assert palabra_esperada.lower() in resultados[0].chunk.lower()


def test_buscar_ordena_y_limita(buscador):
    resultados = buscador.buscar("¿Cuánto sale la pizza?", k=3, similitud_minima=-1)
    assert len(resultados) == 3
    similitudes = [r.similitud for r in resultados]
    assert similitudes == sorted(similitudes, reverse=True)


def test_buscar_pregunta_vacia(buscador):
    with pytest.raises(ValueError):
        buscador.buscar("   ")


# ---------- armado del prompt ----------

def test_system_prompt_incluye_contexto():
    prompt = armar_system_prompt([Resultado("Abrimos a las 19", 0.9)])
    assert "Abrimos a las 19" in prompt


def test_system_prompt_sin_resultados():
    assert "No se encontró información" in armar_system_prompt([])


def test_armar_mensajes_recorta_historial():
    historial = [{"role": "user", "content": str(i)} for i in range(20)]
    mensajes = armar_mensajes("hola", historial, [])
    assert mensajes[0]["role"] == "system"
    assert mensajes[-1] == {"role": "user", "content": "hola"}
    assert len(mensajes) == MENSAJES_DE_HISTORIAL + 2


def test_preguntar_sin_api_key():
    with pytest.raises(ValueError):
        preguntar_al_llm("", [{"role": "user", "content": "hola"}])


# ---------- interfaz (con Groq simulado) ----------

def test_limpiar_historial_saca_fuentes_y_partes():
    historial = [
        {"role": "user", "content": [{"type": "text", "text": "¿Abren hoy?"}]},
        {"role": "assistant", "content": "chunks...", "metadata": {"title": app.TITULO_FUENTES}},
        {"role": "assistant", "content": "Sí, desde las 19."},
    ]
    assert app.limpiar_historial(historial) == [
        {"role": "user", "content": "¿Abren hoy?"},
        {"role": "assistant", "content": "Sí, desde las 19."},
    ]


def test_responder_sin_api_key():
    assert "API Key" in app.responder("hola", [], "")


def test_responder_usa_el_contexto_recuperado(monkeypatch):
    enviados = {}

    def llm_falso(api_key, mensajes):
        enviados["mensajes"] = mensajes
        return "Abrimos a las 19."

    monkeypatch.setattr(app, "preguntar_al_llm", llm_falso)
    fuentes, respuesta = app.responder("¿A qué hora abren?", [], "gsk_falsa")

    assert respuesta.content == "Abrimos a las 19."
    assert fuentes.metadata["title"] == app.TITULO_FUENTES
    assert "19 a 0 hs" in enviados["mensajes"][0]["content"]  # el chunk del horario fue al prompt
