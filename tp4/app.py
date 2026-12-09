"""TP 4: Chatbot con RAG e interfaz en Gradio.

El usuario pregunta -> se buscan en faq.md los chunks más parecidos (embeddings)
-> se le pasan como contexto al LLM de Groq -> el LLM responde.

La lógica del RAG está en rag.py. Acá solo está la interfaz.
"""

import os
from functools import lru_cache

import gradio as gr
import openai

from rag import BuscadorSemantico, Mensaje, Resultado, armar_mensajes, cargar_chunks, preguntar_al_llm

TITULO = "🍕 Asistente de la Pizzería Don Guido"
TITULO_FUENTES = "📚 Información consultada"

EJEMPLOS = [
    "¿A qué hora abren?",
    "¿Hacen envíos?",
    "Soy celíaco, ¿puedo comer algo?",
    "¿Cuánto sale una napolitana?",
    "¿Puedo ir con mi perro?",
]

CSS = """
.gradio-container { max-width: 900px !important; margin: auto; }
#titulo { text-align: center; }
"""

TEMA = gr.themes.Soft(primary_hue="red", secondary_hue="amber", neutral_hue="stone")


@lru_cache(maxsize=1)
def obtener_buscador() -> BuscadorSemantico:
    """Carga el modelo de embeddings y el documento una sola vez."""
    return BuscadorSemantico(cargar_chunks())


def texto_de(contenido) -> str:
    """Gradio puede guardar el contenido como texto o como lista de partes: lo pasa a texto."""
    if isinstance(contenido, str):
        return contenido
    if isinstance(contenido, list):
        return " ".join(texto_de(parte) for parte in contenido)
    if isinstance(contenido, dict):
        return str(contenido.get("text", ""))
    return str(contenido or "")


def limpiar_historial(historial: list[dict]) -> list[Mensaje]:
    """Saca del historial los mensajes de fuentes (tienen título) y deja solo user/assistant."""
    limpio = []
    for mensaje in historial:
        metadata = mensaje.get("metadata") or {}
        if metadata.get("title") or mensaje.get("role") not in ("user", "assistant"):
            continue
        limpio.append({"role": mensaje["role"], "content": texto_de(mensaje["content"])})
    return limpio


def formatear_fuentes(resultados: list[Resultado]) -> str:
    """Muestra los chunks recuperados con su similitud coseno."""
    if not resultados:
        return "No encontré nada relacionado en la base de conocimiento."
    return "\n\n".join(f"**Similitud {r.similitud:.2f}**\n\n{r.chunk}" for r in resultados)


def mensaje_de_error(error: Exception) -> str:
    """Traduce los errores más comunes de la API a un mensaje entendible."""
    if isinstance(error, openai.AuthenticationError):
        return "❌ La API Key no es válida. Revisala en https://console.groq.com/keys"
    if isinstance(error, openai.RateLimitError):
        return "⏳ Se alcanzó el límite de uso de Groq. Esperá un momento y probá de nuevo."
    if isinstance(error, openai.APIConnectionError):
        return "🌐 No me pude conectar con Groq. Revisá tu conexión a internet."
    return f"⚠️ Error: {type(error).__name__}: {error}"


def responder(mensaje: str, historial: list[dict], api_key: str) -> list[gr.ChatMessage] | str:
    """Función principal del chat: RAG + LLM."""
    if not api_key or not api_key.strip():
        return "⚠️ Ingresá tu API Key de Groq arriba para empezar."
    if not mensaje or not mensaje.strip():
        return "Escribime tu consulta 🙂"

    resultados = obtener_buscador().buscar(mensaje)
    mensajes = armar_mensajes(mensaje, limpiar_historial(historial), resultados)

    try:
        respuesta = preguntar_al_llm(api_key, mensajes)
    except (openai.APIError, ValueError) as error:
        return mensaje_de_error(error)

    return [
        # Mensaje plegable con los chunks que encontró el RAG
        gr.ChatMessage(
            content=formatear_fuentes(resultados),
            metadata={"title": TITULO_FUENTES, "status": "done"},
        ),
        gr.ChatMessage(content=respuesta),
    ]


def crear_app() -> gr.Blocks:
    """Arma la interfaz de Gradio."""
    with gr.Blocks(title="Asistente Don Guido") as app:
        gr.Markdown(
            f"# {TITULO}\nPreguntame por horarios, delivery, precios, reservas y más. "
            "Respondo usando la información del local (RAG).",
            elem_id="titulo",
        )
        api_key = gr.Textbox(
            label="Groq API Key",
            placeholder="gsk_...",
            type="password",
            value=os.environ.get("GROQ_API_KEY", ""),
        )
        gr.ChatInterface(
            fn=responder,
            additional_inputs=[api_key],
            # Solo el mensaje: así hacer clic en un ejemplo no borra la API Key
            examples=[[ejemplo] for ejemplo in EJEMPLOS],
            chatbot=gr.Chatbot(height=460, placeholder="¡Hola! ¿En qué te puedo ayudar?"),
            textbox=gr.Textbox(placeholder="Escribí tu consulta...", container=False, scale=7),
        )
    return app


if __name__ == "__main__":
    print("Cargando modelo de embeddings y documento...")
    obtener_buscador()
    crear_app().launch(theme=TEMA, css=CSS)
