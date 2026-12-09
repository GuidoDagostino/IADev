"""TP 3: Elige tu propia aventura con IA (Gradio + Groq).

Interfaz en Gradio. La lógica del juego y la llamada a Groq están en juego.py.

Pantallas:
    1. Inicio: solo la API Key y el botón "Iniciar aventura".
    2. Juego: el chat con la historia, los botones con las opciones y el
       botón "Reiniciar aventura". Cuando la historia llega a FIN se
       ocultan las opciones y ya no se puede seguir jugando.
"""

import os

import gradio as gr
import openai

from juego import (
    MAX_ITERACIONES,
    MAX_OPCIONES,
    Mensaje,
    decisiones_tomadas,
    extraer_opciones,
    mensajes_para_el_modelo,
    nueva_partida,
    partida_terminada,
    pedir_respuesta,
)

TITULO = "Elige tu propia aventura"

CSS = """
.gradio-container { max-width: 860px !important; margin: auto; }
#titulo { text-align: center; }
#titulo h1 { font-size: 2.6rem; letter-spacing: 1px; margin-bottom: 0; }
#titulo p { font-style: italic; opacity: 0.8; }
#tarjeta-inicio {
    border: 2px solid var(--color-accent);
    border-radius: 16px;
    padding: 24px;
    background: var(--block-background-fill);
}
#progreso { text-align: center; font-weight: bold; }
.opcion button, button.opcion { text-align: left !important; justify-content: flex-start !important; }
#fin {
    text-align: center;
    border: 2px dashed var(--color-accent);
    border-radius: 12px;
    padding: 12px;
}
"""

TEMA = gr.themes.Soft(
    primary_hue="amber",
    secondary_hue="orange",
    neutral_hue="stone",
    font=[gr.themes.GoogleFont("Merriweather"), "Georgia", "serif"],
)


# ---------- Armado de pantallas ----------

def para_mostrar(mensajes: list[Mensaje]) -> list[Mensaje]:
    """Lo que se ve en el chat: todo menos el system prompt y el mensaje inicial."""
    return [
        {"role": m["role"], "content": m["content"]}
        for m in mensajes[2:]
        if m["role"] in ("user", "assistant")
    ]


def botones_para(mensajes: list[Mensaje]) -> list[gr.Button]:
    """Arma los botones de opciones a partir de la última respuesta del narrador."""
    if not mensajes or partida_terminada(mensajes):
        return [gr.Button(visible=False) for _ in range(MAX_OPCIONES)]

    opciones = extraer_opciones(mensajes[-1]["content"])
    if not opciones:
        # Si el modelo no respetó el formato, ofrecemos botones genéricos
        opciones = [f"Opción {numero}" for numero in range(1, MAX_OPCIONES + 1)]

    return [
        gr.Button(value=opciones[i], visible=True, interactive=True)
        if i < len(opciones)
        else gr.Button(visible=False)
        for i in range(MAX_OPCIONES)
    ]


def texto_progreso(mensajes: list[Mensaje]) -> str:
    """Indica en qué decisión va el jugador."""
    if partida_terminada(mensajes):
        return "🏁 Fin de la aventura"
    actual = min(decisiones_tomadas(mensajes) + 1, MAX_ITERACIONES)
    return f"🧭 Decisión {actual} de {MAX_ITERACIONES}"


def pantalla_inicio(aviso: str = "") -> tuple:
    """Muestra la pantalla de inicio (con un aviso opcional) y oculta la del juego."""
    return (
        [],                                        # estado
        [],                                        # chat
        gr.Column(visible=True),                   # pantalla de inicio
        gr.Column(visible=False),                  # pantalla de juego
        gr.Markdown(value=aviso, visible=bool(aviso)),
        "",                                        # progreso
        gr.Markdown(visible=False),                # cartel de fin
        gr.Button(interactive=True),               # reiniciar
        *[gr.Button(visible=False) for _ in range(MAX_OPCIONES)],
    )


def pantalla_juego(mensajes: list[Mensaje], aviso_chat: str = "") -> tuple:
    """Muestra la pantalla del juego con la partida actual."""
    chat = para_mostrar(mensajes)
    if aviso_chat:
        chat.append({"role": "assistant", "content": aviso_chat})

    return (
        mensajes,
        chat,
        gr.Column(visible=False),
        gr.Column(visible=True),
        gr.Markdown(visible=False),
        texto_progreso(mensajes),
        gr.Markdown(visible=partida_terminada(mensajes)),
        gr.Button(interactive=True),
        *botones_para(mensajes),
    )


def mensaje_de_error(error: Exception) -> str:
    """Traduce los errores más comunes de la API a un mensaje entendible."""
    if isinstance(error, openai.AuthenticationError):
        return "❌ La API Key no es válida. Revisala en https://console.groq.com/keys"
    if isinstance(error, openai.RateLimitError):
        return "⏳ Se alcanzó el límite de uso de Groq. Esperá un momento y probá de nuevo."
    if isinstance(error, openai.APIConnectionError):
        return "🌐 No me pude conectar con Groq. Revisá tu conexión a internet."
    return f"⚠️ Error: {type(error).__name__}: {error}"


# ---------- Acciones del juego ----------

def comenzar(api_key: str) -> tuple:
    """Arranca una aventura nueva. Si algo falla, se queda en la pantalla de inicio."""
    if not api_key or not api_key.strip():
        return pantalla_inicio("⚠️ Ingresá tu API Key de Groq para empezar.")

    mensajes = nueva_partida()
    try:
        texto = pedir_respuesta(api_key, mensajes)
    except (openai.APIError, ValueError) as error:
        return pantalla_inicio(mensaje_de_error(error))

    return pantalla_juego(mensajes + [{"role": "assistant", "content": texto}])


def elegir(opcion: str, api_key: str, mensajes: list[Mensaje]) -> tuple:
    """Se ejecuta al tocar un botón. 'opcion' es el texto del botón, ej: '2. Huir por el bosque'."""
    # Si la historia ya dio FIN no se puede seguir iterando
    if not mensajes or partida_terminada(mensajes):
        return pantalla_juego(mensajes)

    con_eleccion = mensajes + [{"role": "user", "content": opcion}]
    try:
        texto = pedir_respuesta(api_key, mensajes_para_el_modelo(con_eleccion))
    except (openai.APIError, ValueError) as error:
        # No guardamos la elección: los mismos botones quedan para reintentar
        return pantalla_juego(mensajes, f"{mensaje_de_error(error)} Probá de nuevo.")

    return pantalla_juego(con_eleccion + [{"role": "assistant", "content": texto}])


def bloquear_botones() -> list[gr.Button]:
    """Mientras el modelo piensa no se pueden tocar los botones (evita elegir dos veces)."""
    return [gr.Button(interactive=False) for _ in range(MAX_OPCIONES + 1)]


# ---------- Interfaz ----------

def crear_app() -> gr.Blocks:
    """Arma la interfaz de Gradio y conecta los eventos."""
    with gr.Blocks(title=TITULO) as app:
        estado = gr.State([])  # la conversación completa de esta partida

        gr.Markdown(
            f"# 🗺️ {TITULO}\nUna aventura interactiva en la que tus decisiones determinan el destino.",
            elem_id="titulo",
        )

        # Pantalla 1: inicio
        with gr.Column(visible=True, elem_id="tarjeta-inicio") as inicio:
            api_key = gr.Textbox(
                label="Groq API Key",
                placeholder="gsk_...",
                type="password",
                value=os.environ.get("GROQ_API_KEY", ""),
            )
            aviso_inicio = gr.Markdown(visible=False)
            boton_iniciar = gr.Button("⚔️ Iniciar aventura", variant="primary", size="lg")

        # Pantalla 2: juego
        with gr.Column(visible=False) as juego:
            progreso = gr.Markdown(elem_id="progreso")
            chat = gr.Chatbot(label="Aventura", height=480, buttons=["copy_all"])
            with gr.Column():
                botones_opciones = [
                    gr.Button(visible=False, elem_classes="opcion") for _ in range(MAX_OPCIONES)
                ]
            cartel_fin = gr.Markdown(
                "### 📜 La aventura terminó\nApretá **Reiniciar aventura** para vivir otra historia.",
                visible=False,
                elem_id="fin",
            )
            boton_reiniciar = gr.Button("🔄 Reiniciar aventura", variant="secondary")

        salidas = [
            estado, chat, inicio, juego, aviso_inicio, progreso, cartel_fin,
            boton_reiniciar, *botones_opciones,
        ]
        botones_bloqueables = [*botones_opciones, boton_reiniciar]

        boton_iniciar.click(comenzar, inputs=[api_key], outputs=salidas)
        api_key.submit(comenzar, inputs=[api_key], outputs=salidas)

        boton_reiniciar.click(bloquear_botones, outputs=botones_bloqueables).then(
            comenzar, inputs=[api_key], outputs=salidas
        )

        for boton in botones_opciones:
            # Primero se bloquean los botones y después se pide la respuesta.
            # 'boton' como input le pasa a 'elegir' el texto del botón tocado.
            boton.click(bloquear_botones, outputs=botones_bloqueables).then(
                elegir, inputs=[boton, api_key, estado], outputs=salidas
            )

    return app


if __name__ == "__main__":
    crear_app().launch(theme=TEMA, css=CSS)
