"""Tests del juego. No llaman a Groq: la respuesta del modelo se simula."""

import pytest

import app
from juego import (
    AVISO_ULTIMA_DECISION,
    MAX_ITERACIONES,
    decisiones_tomadas,
    es_final,
    extraer_opciones,
    mensajes_para_el_modelo,
    nueva_partida,
    partida_terminada,
    pedir_respuesta,
)

ESCENA = """**Narración:**

Despertás en una cueva oscura. A lo lejos se escucha agua.

**¿Qué haces?**

1. Seguir el ruido del agua.
2) Prender una antorcha.
**3.** Quedarte quieto.
"""

DESENLACE = "Lográs salir de la cueva y ves el sol.\n\nFIN"


# ---------- es_final ----------

@pytest.mark.parametrize("texto", ["Ganaste.\nFIN", "Moriste.\nFIN.", "Final\n**FIN**", "FIN\n  "])
def test_es_final_detecta_fin(texto):
    assert es_final(texto)


@pytest.mark.parametrize("texto", [ESCENA, "", "FINAL feliz pero sigue"])
def test_es_final_sin_fin(texto):
    assert not es_final(texto)


def test_es_final_tipo_invalido():
    with pytest.raises(TypeError):
        es_final(None)


# ---------- extraer_opciones ----------

def test_extraer_opciones_distintos_formatos():
    assert extraer_opciones(ESCENA) == [
        "1. Seguir el ruido del agua.",
        "2. Prender una antorcha.",
        "3. Quedarte quieto.",
    ]


def test_extraer_opciones_maximo_tres():
    texto = "¿Qué haces?\n1. a\n2. b\n3. c\n4. d"
    assert len(extraer_opciones(texto)) == 3


def test_extraer_opciones_sin_opciones():
    assert extraer_opciones(DESENLACE) == []


# ---------- estado de la partida ----------

def partida_con(decisiones: int, ultima: str = ESCENA) -> list[dict]:
    """Arma una partida con N decisiones tomadas."""
    mensajes = nueva_partida() + [{"role": "assistant", "content": ESCENA}]
    for i in range(decisiones):
        mensajes += [{"role": "user", "content": "1. algo"}, {"role": "assistant", "content": ESCENA}]
    mensajes[-1]["content"] = ultima
    return mensajes


def test_decisiones_tomadas_no_cuenta_mensaje_inicial():
    assert decisiones_tomadas(partida_con(0)) == 0
    assert decisiones_tomadas(partida_con(3)) == 3


def test_partida_terminada():
    assert not partida_terminada(partida_con(1))
    assert partida_terminada(partida_con(2, DESENLACE))
    assert not partida_terminada([])


def test_aviso_ultima_decision_solo_al_llegar_al_maximo():
    antes = partida_con(MAX_ITERACIONES - 1)
    assert mensajes_para_el_modelo(antes) == antes

    al_limite = partida_con(MAX_ITERACIONES - 1) + [{"role": "user", "content": "1. algo"}]
    enviados = mensajes_para_el_modelo(al_limite)
    assert enviados[-1] == {"role": "system", "content": AVISO_ULTIMA_DECISION}
    assert len(al_limite) == len(enviados) - 1  # no modifica la partida guardada


def test_pedir_respuesta_sin_api_key():
    with pytest.raises(ValueError):
        pedir_respuesta("   ", nueva_partida())


# ---------- interfaz (con Groq simulado) ----------

def test_comenzar_sin_api_key_se_queda_en_inicio():
    salida = app.comenzar("")
    estado, chat, inicio, juego = salida[:4]
    assert estado == [] and inicio.visible and not juego.visible


def test_comenzar_muestra_el_juego(monkeypatch):
    monkeypatch.setattr(app, "pedir_respuesta", lambda key, msgs: ESCENA)
    estado, chat, inicio, juego, *_ , b1, b2, b3 = app.comenzar("gsk_falsa")
    assert juego.visible and not inicio.visible
    assert chat == [{"role": "assistant", "content": ESCENA}]  # no muestra system ni inicial
    assert b1.value == "1. Seguir el ruido del agua." and b3.visible


def test_no_se_puede_seguir_despues_de_fin(monkeypatch):
    llamadas = []
    monkeypatch.setattr(app, "pedir_respuesta", lambda key, msgs: llamadas.append(1) or ESCENA)
    terminada = partida_con(2, DESENLACE)

    salida = app.elegir("1. algo", "gsk_falsa", terminada)

    assert llamadas == []                                   # no llamó al modelo
    assert salida[0] == terminada                           # la partida no cambió
    assert salida[6].visible                             # cartel de fin visible
    assert all(not b.visible for b in salida[-3:])       # sin opciones


def test_elegir_con_error_conserva_la_partida(monkeypatch):
    def falla(key, msgs):
        raise ValueError("boom")

    monkeypatch.setattr(app, "pedir_respuesta", falla)
    partida = partida_con(1)
    salida = app.elegir("2. Prender una antorcha.", "gsk_falsa", partida)
    assert salida[0] == partida
    assert "boom" in salida[1][-1]["content"]
