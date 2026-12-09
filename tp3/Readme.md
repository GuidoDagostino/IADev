# TP 3: Elige tu propia aventura con IA

Juego tipo *Elige tu propia aventura* donde un LLM de **Groq** (`openai/gpt-oss-20b`, API de **Chat Completions**) narra la historia y el jugador decide con botones. Interfaz en **Gradio**. Es la versión mejorada del ejercicio de la clase 27.

## Consignas cumplidas

* Al principio solo se ve la **API Key** y el botón **Iniciar aventura**.
* El chat aparece recién cuando arranca la aventura.
* Botón **Reiniciar aventura** para empezar una historia nueva.
* Cuando el narrador responde **FIN** se ocultan las opciones y ya no se puede seguir jugando (también se valida en el servidor, no solo en la pantalla).
* Estilo visual propio: tema `Soft` en tonos ámbar, tipografía Merriweather y CSS personalizado.

## Extras

* Indicador de progreso: *Decisión 2 de 5*.
* En la última decisión se le agrega al modelo un aviso para que cierre la historia, por si se olvida de terminar a las 5 iteraciones.
* Los botones se bloquean mientras el modelo piensa (no se puede elegir dos veces).
* Mensajes de error claros: API Key inválida, límite de uso, sin conexión.
* Si se definió la variable de entorno `GROQ_API_KEY`, el campo viene precargado.

## Estructura

```
/
├── app.py            # interfaz Gradio (pantallas y eventos)
├── juego.py          # lógica: system prompt, llamada a Groq, detectar FIN y opciones
├── test_juego.py     # tests con pytest (Groq simulado, no gasta tokens)
└── requirements.txt
```

```mermaid
flowchart LR
    Usuario -->|elige opción| App[app.py - Gradio]
    App --> Juego[juego.py]
    Juego -->|chat completions| Groq[(Groq API)]
```

## Cómo correrlo

```
pip install -r requirements.txt
python app.py
```

Se abre en `http://127.0.0.1:7860`. La API Key se saca en https://console.groq.com/keys

## Tests

```
python -m pytest -q
```
