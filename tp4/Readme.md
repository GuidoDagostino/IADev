# TP 4: Chatbot con RAG

Asistente virtual de atención al público de una pizzería (ficticia) que responde **solo con la información de su documento**, usando **RAG** (Retrieval Augmented Generation). Es el ejercicio de la clase 32: chatbot con RAG + interfaz **Gradio**.

## Cómo funciona

1. **Chunking:** `faq.md` se divide en fragmentos usando `---` como separador.
2. **Embeddings:** cada chunk se convierte en un vector con `paraphrase-multilingual-MiniLM-L12-v2` (SentenceTransformers). Se calculan una sola vez, al arrancar.
3. **Búsqueda semántica:** la pregunta del usuario también se convierte en embedding y con `cos_sim` + `topk` se buscan los 3 chunks más parecidos. Los que tienen similitud menor a 0.25 se descartan.
4. **LLM:** los chunks encontrados van como contexto en el **system prompt** y Groq (`openai/gpt-oss-20b`, Chat Completions) arma la respuesta. Si no hay contexto, se disculpa en vez de inventar.

```mermaid
flowchart LR
    P[Pregunta] --> E[Embedding]
    E -->|similitud coseno / topk| C[Chunks de faq.md]
    C -->|contexto en system prompt| LLM[Groq]
    P --> LLM
    LLM --> R[Respuesta]
```

## Características

* Mantiene el historial de la conversación (últimos 6 mensajes).
* Debajo de cada respuesta hay un desplegable **📚 Información consultada** con los chunks que encontró el RAG y su similitud.
* Preguntas de ejemplo para probar rápido.
* Rechaza amablemente las preguntas que no tienen que ver con el local.
* Para usarlo con otro negocio, alcanza con cambiar `faq.md` (y el system prompt en `rag.py`).

## Estructura

```
/
├── app.py            # interfaz Gradio (ChatInterface)
├── rag.py            # chunking, embeddings, búsqueda y llamada a Groq
├── faq.md            # base de conocimiento
├── test_rag.py       # tests con pytest (Groq simulado)
└── requirements.txt
```

## Cómo correrlo

```
pip install -r requirements.txt
python app.py
```

La primera vez descarga el modelo de embeddings (~450 MB). Se abre en `http://127.0.0.1:7860`. La API Key se saca en https://console.groq.com/keys

## Tests

```
python -m pytest -q
```

Los tests de búsqueda usan el modelo de embeddings real y verifican que, por ejemplo, *"¿Me la traen a casa?"* encuentre el chunk de delivery.
