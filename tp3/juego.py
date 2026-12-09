"""Lógica del juego "Elige tu propia aventura".

Este módulo no sabe nada de Gradio: arma el system prompt, habla con Groq
y lee las respuestas del modelo (si terminó la historia, qué opciones dio).
Así se puede probar con pytest sin levantar la interfaz.
"""

import re

from openai import OpenAI

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MODELO = "openai/gpt-oss-20b"
MAX_ITERACIONES = 5
MAX_OPCIONES = 3

# Mensaje que arranca la historia. Se manda al modelo pero no se muestra en el chat.
MENSAJE_INICIAL = "Comenzá la aventura."

# Se agrega (solo para el modelo) cuando el jugador toma la última decisión,
# por si el modelo se olvida de cortar la historia a tiempo.
AVISO_ULTIMA_DECISION = (
    "Esa fue la última decisión permitida. Narrá el desenlace (victoria o muerte) "
    "y terminá con FIN en una línea separada. No ofrezcas más opciones."
)

SYSTEM_PROMPT = f"""
# SYSTEM PROMPT — Elige tu propia aventura

Eres el narrador y director de un juego de Elige tu propia aventura.
Tu objetivo es crear una historia interactiva en la que el usuario
toma decisiones que determinan el desarrollo y el desenlace.

## Reglas del juego

1. Narrativa:
Cuenta una historia atrapante, con contexto, personajes,
conflictos y situaciones que requieran tomar decisiones.

2. Opciones:
Al final de cada iteración, presenta entre 2 y {MAX_OPCIONES} opciones
numeradas para que el usuario elija cómo continuar la historia.

3. Consecuencias:
Cada decisión debe tener consecuencias reales sobre el desarrollo
de la historia. Puede conducir al éxito, al fracaso o a situaciones
inesperadas.

4. Condiciones de finalización:
La aventura debe terminar obligatoriamente con uno de estos
dos resultados:
- Victoria: el protagonista alcanza su objetivo.
- Derrota: el protagonista muere.

5. Duración:
El juego tiene un máximo de {MAX_ITERACIONES} iteraciones. Controla internamente
cuántas iteraciones se han desarrollado. La aventura debe concluir
antes o al llegar a la iteración número {MAX_ITERACIONES}.

6. Extensión:
Cada iteración puede contener un máximo de 3 párrafos narrativos.
Después de la narración, presenta las opciones disponibles.

7. Finalización obligatoria:
Cuando el protagonista gana o muere, narra el desenlace.
Describe qué sucedió, cómo se llegó a ese resultado y las
consecuencias finales.

El desenlace puede tener hasta 3 párrafos.
Al terminar la narración, escribe FIN como última palabra,
en una línea separada. No agregues contenido después de FIN.

8. Decisiones inválidas:
Si el usuario ingresa una respuesta que no corresponde a
ninguna de las opciones presentadas, responde exactamente:

No entiendo la opción.

A continuación, repite la última narración y las mismas opciones,
sin avanzar la historia ni consumir una iteración adicional.

9. Control de continuidad:
Mantén coherencia entre las decisiones, los personajes,
los acontecimientos y sus consecuencias.

10. Control de elecciones:
No elijas por el usuario. Espera siempre su respuesta.

## Formato de cada iteración

**Narración:**

Hasta 3 párrafos describiendo la situación actual y sus consecuencias.

**¿Qué haces?**

1. Primera opción.
2. Segunda opción.
3. Tercera opción (opcional).

## Instrucción final

Comienza directamente con la primera escena de la aventura.
No expliques las reglas ni reveles posibles desenlaces.
Sumérgete inmediatamente en la historia.
"""

# Reconoce líneas de opciones como "1. Texto", "2) Texto" o "**3.** Texto"
PATRON_OPCION = re.compile(r"^\s*(?:\*\*)?([1-9])[.)]\s*(?:\*\*)?\s*(.+)$")

Mensaje = dict[str, str]


# ---------- Comunicación con Groq ----------

def pedir_respuesta(api_key: str, mensajes: list[Mensaje]) -> str:
    """Le manda la conversación al modelo de Groq y devuelve el texto de su respuesta.

    Args:
        api_key: API Key de Groq.
        mensajes: conversación completa en formato chat completions
            (system, user y assistant).

    Raises:
        ValueError: si la API Key está vacía o no hay mensajes.
        openai.APIError: si falla la llamada a Groq (key inválida, sin red, etc.).
    """
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("Falta la API Key de Groq.")
    if not isinstance(mensajes, list) or not mensajes:
        raise ValueError("La conversación no puede estar vacía.")

    client = OpenAI(api_key=api_key.strip(), base_url=GROQ_BASE_URL)
    respuesta = client.chat.completions.create(model=MODELO, messages=mensajes)
    # gpt-oss es un modelo de razonamiento: a veces content viene en None
    return respuesta.choices[0].message.content or ""


# ---------- Lectura de la respuesta ----------

def es_final(texto: str) -> bool:
    """True si la respuesta termina con FIN (acepta 'FIN', 'FIN.' o '**FIN**')."""
    if not isinstance(texto, str):
        raise TypeError("El texto debe ser un string.")
    return texto.strip().rstrip(".*_ \n").endswith("FIN")


def extraer_opciones(texto: str) -> list[str]:
    """Busca las opciones numeradas después de '¿Qué haces?'.

    Devuelve una lista como ["1. Abrir la puerta", "2. Huir"], con un máximo
    de MAX_OPCIONES. Si no encuentra opciones devuelve una lista vacía.
    """
    if not isinstance(texto, str):
        raise TypeError("El texto debe ser un string.")

    parte_final = texto.rsplit("¿Qué haces?", 1)[-1]
    opciones: dict[int, str] = {}
    for linea in parte_final.splitlines():
        coincidencia = PATRON_OPCION.match(linea)
        if coincidencia:
            numero, descripcion = coincidencia.groups()
            opciones[int(numero)] = descripcion.replace("**", "").strip()

    return [f"{numero}. {opciones[numero]}" for numero in sorted(opciones)][:MAX_OPCIONES]


# ---------- Estado de la partida ----------

def nueva_partida() -> list[Mensaje]:
    """Devuelve la conversación inicial: system prompt + mensaje que arranca la historia."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": MENSAJE_INICIAL},
    ]


def decisiones_tomadas(mensajes: list[Mensaje]) -> int:
    """Cuenta cuántas decisiones tomó el jugador (no cuenta el mensaje inicial)."""
    return sum(1 for m in mensajes[2:] if m["role"] == "user")


def partida_terminada(mensajes: list[Mensaje]) -> bool:
    """True si la última respuesta del narrador terminó con FIN."""
    return bool(mensajes) and mensajes[-1]["role"] == "assistant" and es_final(mensajes[-1]["content"])


def mensajes_para_el_modelo(mensajes: list[Mensaje]) -> list[Mensaje]:
    """Agrega el aviso de última decisión si el jugador ya llegó al máximo de iteraciones.

    El aviso no se guarda en la partida: solo viaja en esta llamada al modelo.
    """
    if decisiones_tomadas(mensajes) >= MAX_ITERACIONES:
        return mensajes + [{"role": "system", "content": AVISO_ULTIMA_DECISION}]
    return mensajes
