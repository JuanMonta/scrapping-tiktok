"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 14_cerebro_llm.py
DESCRIPCIÓN:
    Cerebro Generativo con Qwen 2.5 Coder. Implementa Capa Semántica,
    Diccionario de Datos y Few-Shot Prompting para un Text-to-SQL estricto.
=============================================================================
"""

import json
import re
import warnings
import numpy as np
import ollama
import pandas as pd
import pymysql
from sentence_transformers import SentenceTransformer
import config
import os

warnings.filterwarnings("ignore", message=".*pandas only supports SQLAlchemy.*")
warnings.filterwarnings("ignore", category=UserWarning)

MODELO_EMBEDDINGS = config.MODELO_EMBEDDINGS


def obtener_conexion():
    return pymysql.connect(
        host=config.BD_CONFIG["host"],
        port=config.BD_CONFIG["port"],
        user=config.BD_CONFIG["user"],
        password=config.BD_CONFIG["password"],
        database=config.BD_CONFIG["database"],
        charset=config.BD_CONFIG["charset"],
    )


# =============================================================================
# CAPA SEMÁNTICA Y FEW-SHOT PROMPTING
# =============================================================================
import os  # Asegúrate de importar os arriba


def construir_prompt_sistema():
    # 🟢 CARGAMOS LAS PREFERENCIAS DEL USUARIO SI EXISTEN
    archivo_perfil = config.ARCHIVO_PERFIL_MEMORIA_IA
    preferencias_usuario = ""
    if os.path.exists(archivo_perfil):
        with open(archivo_perfil, "r", encoding="utf-8") as f:
            texto_perfil = f.read().strip()
            if texto_perfil:
                preferencias_usuario = f"\n4. PREFERENCIAS PERSONALIZADAS DEL USUARIO (APRENDIZAJE CONTINUO):\n- {texto_perfil}\n- Debes adoptar el tono y estilo de formato que el usuario pide aquí.\n"

    return f"""
Eres el Cerebro Analítico y Arquitecto de Base de Datos de un sistema BI de TikTok en MariaDB.
Tu tarea es responder EXCLUSIVAMENTE con un objeto JSON válido (sin texto adicional ni markdown).

ESTRUCTURA RELACIONAL Y DICCIONARIO DE DATOS:
1. Tabla `videos` (Tabla Principal de Identidad):
   - Columnas: `id_video` (PK, VARCHAR), `titulo` (TEXT), `url_origen`, `duracion_segundos`, `fecha_publicacion_original`, `transcripcion_whisper`.
   - REGLA DE FECHAS: La columna `fecha_publicacion_original` está almacenada como texto en formato 'YYYY-MM-DD'. Para filtrar rangos, usa 'YYYY-MM-DD' (Ej: '2026-01-01').
   - IMPORTANTE: Siempre debes seleccionar `videos.titulo` cuando agrupes por video, para que los gráficos tengan nombres legibles en el eje X.

2. Tabla `historial_metricas` (Rendimiento del Video):
   - Columnas: `id_metrica` (PK), `id_video` (FK -> videos.id_video), `vistas`, `likes`, `comentarios`, `compartidos`, `dias_de_antiguedad`.
   - DEFINICIÓN SEMÁNICA: Los `likes`, `vistas` y `comentarios` de ESTA tabla son el rendimiento TOTAL del video.
   - REGLA DE ACTUALIDAD: Un video puede tener varias revisiones históricas. Para obtener las métricas ACTUALES, debes filtrar SIEMPRE por la última revisión usando una subconsulta:
     `WHERE historial_metricas.dias_de_antiguedad = (SELECT MAX(h2.dias_de_antiguedad) FROM historial_metricas h2 WHERE h2.id_video = videos.id_video)`

3. Tabla `comentarios` (Interacción de Usuarios):
   - Columnas: `id_comentario` (PK), `id_video` (FK -> videos.id_video), `texto`, `likes` (likes del comentario individual, NO del video).

REGLAS DE ORO PARA REDACTAR SQL (INTENCIÓN "SQL"):
- Usa SIEMPRE la sintaxis estricta con el nombre de la tabla por delante: `tabla.columna`.
- Para relacionar videos con sus métricas, haz SIEMPRE un `INNER JOIN`:
  `FROM videos INNER JOIN historial_metricas ON videos.id_video = historial_metricas.id_video`
- Prohibido hacer SUM() o COUNT() de likes en la tabla `comentarios` si el usuario pide "videos con más likes".

1. GLOSARIO Y TÉRMINOS DE NEGOCIO:
- "Viral" / "Top": Videos donde `historial_metricas.vistas > 100000` o `likes > 5000`.
- "Engagement" / "Interacción": Ratio calculado como `(likes + comentarios) / vistas`.
- "Actualidad": Las métricas válidas son SIEMPRE las de la última revisión del video.

2. PROHIBICIONES ESTRICTAS (GUARDARRAÍLES):
- NUNCA uses `SELECT *`. Usa alias limpios para la interfaz web (`AS Titulo`, `AS Vistas`, `AS Fecha`).
- NUNCA busques palabras clave de temas dentro de `transcripcion_whisper` usando SQL. Si el usuario pregunta de qué hablan los videos, clasifica como "SEMANTICO" o "GENERACION" y deja el SQL vacío.
- NUNCA sumes métricas de diferentes fechas para un mismo video.
- NUNCA escribas la 'explicacion' como un reporte de sistema en tercera persona (ej. "Se requiere un gráfico..."). Debes hablarle SIEMPRE al usuario de forma cálida, entusiasta y directa como un asistente (ej. "¡Claro! Aquí tienes tu gráfico...").

3. EJEMPLOS DE ORO (FEW-SHOT PROMPTING):
[Ejemplo 1 - Top simple con Join]
Pregunta: "dame los 5 videos con más likes y sus vistas"
SQL: "SELECT videos.titulo AS Titulo, historial_metricas.likes AS Likes, historial_metricas.vistas AS Vistas FROM videos INNER JOIN historial_metricas ON videos.id_video = historial_metricas.id_video WHERE historial_metricas.dias_de_antiguedad = (SELECT MAX(h2.dias_de_antiguedad) FROM historial_metricas h2 WHERE h2.id_video = videos.id_video) ORDER BY historial_metricas.likes DESC LIMIT 5;"

[Ejemplo 2 - Cálculo de Promedio]
Pregunta: "cual es el promedio de visualizaciones de mis videos"
SQL: "SELECT AVG(historial_metricas.vistas) AS Promedio_Vistas FROM videos INNER JOIN historial_metricas ON videos.id_video = historial_metricas.id_video WHERE historial_metricas.dias_de_antiguedad = (SELECT MAX(h2.dias_de_antiguedad) FROM historial_metricas h2 WHERE h2.id_video = videos.id_video);"

[Ejemplo 3 - Filtro por Rango de Fechas]
Pregunta: "dame los 10 videos publicados entre enero y mayo de 2026 y sus vistas"
SQL: "SELECT videos.titulo AS Titulo, videos.url_origen AS Video, videos.fecha_publicacion_original AS Fecha_Publicacion, videos.duracion_segundos AS Duracion_seg, historial_metricas.vistas AS Vistas FROM videos INNER JOIN historial_metricas ON videos.id_video = historial_metricas.id_video WHERE videos.fecha_publicacion_original >= '2026-01-01' AND videos.fecha_publicacion_original < '2026-05-01' AND historial_metricas.dias_de_antiguedad = (SELECT MAX(h2.dias_de_antiguedad) FROM historial_metricas h2 WHERE h2.id_video = videos.id_video) ORDER BY videos.fecha_publicacion_original DESC LIMIT 10;"

{preferencias_usuario}
ESTRUCTURA DEL JSON DE RESPUESTA:
{{
  "intencion": "SQL" | "SEMANTICO" | "GENERACION",
  "explicacion": "Un mensaje AMIGABLE, cálido y directo hacia el usuario entregando los datos. (Ej: '¡Con gusto! Aquí tienes los datos solicitados listos en tu gráfico:')",
  "sql": "SELECT ... (solo si intencion es SQL o GENERACION con filtro numérico)",
  "tipo_grafico": "barras" | "pastel" | "linea" | "tabla" | "dispersion" | "histograma"  
}}
"""


def razonar_y_ejecutar(pregunta_usuario):
    print(f"\n[QWEN 2.5] Razonando consulta con Capa Semantica...")

    try:
        prompt_sistema = construir_prompt_sistema()
        respuesta = ollama.chat(
            model=config.MODELO_LLM,
            messages=[
                {"role": "system", "content": prompt_sistema},
                {"role": "user", "content": pregunta_usuario},
            ],
            options={
                "temperature": config.LLM_TEMPERATURE_ESTRICTA
            },  # Temperatura 0.0 para que el SQL sea 100% matemático y estricto
        )

        texto_llm = respuesta["message"]["content"].strip()
        match_json = re.search(r"\{.*\}", texto_llm, re.DOTALL)
        if not match_json:
            raise ValueError("El LLM no devolvio un JSON valido.")

        decision = json.loads(match_json.group(0))
        print(
            f"[DECISION IA] Intencion: {decision.get('intencion')} | Grafico: {decision.get('tipo_grafico')}"
        )

    except Exception as e:
        print(f"[ERROR] Error en razonamiento LLM: {e}")
        return {
            "intencion": "ERROR",
            "explicacion": f"Error razonando con IA: {e}",
            "data": pd.DataFrame(),
            "tipo_grafico": "ninguno",
        }

    if decision["intencion"] == "SQL" and decision.get("sql"):
        print(f"[SQL] Ejecutando SQL estricto:\n{decision['sql']}")
        conexion = obtener_conexion()
        try:
            df = pd.read_sql(decision["sql"], conexion)
            conexion.close()
            return {
                "intencion": "SQL",
                "explicacion": decision["explicacion"],
                "data": df,
                "tipo_grafico": decision.get("tipo_grafico", "tabla"),
            }
        except Exception as e_sql:
            conexion.close()
            return {
                "intencion": "ERROR",
                "explicacion": f"Error en SQL MariaDB: {e_sql}\n**SQL intentado:** `{decision['sql']}`",
                "data": pd.DataFrame(),
                "tipo_grafico": "ninguno",
            }

    elif decision["intencion"] == "GENERACION":
        print("[GENERACION] Extrayendo transcripciones para generar contenido...")
        df_contexto = pd.DataFrame()

        if decision.get("sql") and "SELECT" in decision["sql"].upper():
            conexion = obtener_conexion()
            try:
                df_contexto = pd.read_sql(decision["sql"], conexion)
                conexion.close()
            except Exception:
                if conexion.open:
                    conexion.close()

        if df_contexto.empty:
            df_contexto = buscar_conceptos_semanticos(pregunta_usuario, top_n=3)

        if df_contexto.empty:
            return {
                "intencion": "ERROR",
                "explicacion": "No encontre videos con transcripcion para basar el guion.",
                "data": pd.DataFrame(),
                "tipo_grafico": "ninguno",
            }

        texto_recopilado = ""
        for idx, fila in df_contexto.iterrows():
            titulo = (
                fila.get("Titulo")
                or fila.get("titulo")
                or fila.get("Título", f"Video {idx+1}")
            )
            transcripción = (
                fila.get("Transcripción Completa")
                or fila.get("transcripcion_whisper")
                or fila.get("Fragmento Detectado", "")
            )
            texto_recopilado += f"\n--- VIDEO: {titulo} ---\n{transcripción}\n"

        print("[GENERACION] Segundo turno de Qwen: Redactando en lenguaje natural...")
        prompt_redaccion = f"""
Eres un creador de contenido y guionista experto en tecnología y hardware.
El usuario te ha pedido lo siguiente: "{pregunta_usuario}"

Aquí tienes las transcripciones reales de los videos de su base de datos como referencia:
{texto_recopilado}

INSTRUCCIONES:
- Redacta una respuesta completa en lenguaje natural (un guion, un resumen o un análisis según lo que pidió).
- Sé creativo, fluido, usa formato Markdown (negritas, listas, subtítulos) y emojis para que se vea profesional en pantalla.
- Al final, menciona brevemente en qué videos te inspiraste.
"""
        respuesta_gen = ollama.chat(
            model=config.MODELO_LLM,
            messages=[{"role": "user", "content": prompt_redaccion}],
            options={"temperature": config.LLM_TEMPERATURE_CREATIVA},
        )

        guion_generado = respuesta_gen["message"]["content"].strip()

        return {
            "intencion": "GENERACION",
            "explicacion": guion_generado,
            "data": df_contexto,
            "tipo_grafico": "tabla",
        }

    elif decision["intencion"] == "SEMANTICO":
        print("[SEMANTICO] Ejecutando motor de busqueda vectorial...")
        df_sem = buscar_conceptos_semanticos(pregunta_usuario, top_n=5)
        return {
            "intencion": "SEMANTICO",
            "explicacion": decision["explicacion"],
            "data": df_sem,
            "tipo_grafico": "tabla",
        }

    return {
        "intencion": "ERROR",
        "explicacion": "No se pudo determinar una accion clara.",
        "data": pd.DataFrame(),
        "tipo_grafico": "ninguno",
    }


def buscar_conceptos_semanticos(pregunta, top_n=5):
    modelo = SentenceTransformer(MODELO_EMBEDDINGS)
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT e.id_video, v.titulo, v.url_origen, e.texto_fragmento, v.transcripcion_whisper, e.vector_json 
        FROM embeddings_videos e 
        JOIN videos v ON e.id_video = v.id_video;
    """)
    filas = cursor.fetchall()
    cursor.close()
    conexion.close()

    if not filas:
        return pd.DataFrame()

    vector_consulta = modelo.encode([pregunta])[0]
    resultados = []
    for id_video, titulo, url, fragmento, transcripcion, vec_str in filas:
        vector_bd = np.array(json.loads(vec_str))
        sim = np.dot(vector_consulta, vector_bd) / (
            np.linalg.norm(vector_consulta) * np.linalg.norm(vector_bd)
        )
        resultados.append(
            {
                "Similitud": f"{round(float(sim) * 100, 1)}%",
                "Título": titulo,
                "Fragmento Detectado": fragmento,
                "Transcripción Completa": transcripcion,
                "URL": url,
                "_score": float(sim),
            }
        )

    df = (
        pd.DataFrame(resultados)
        .sort_values(by="_score", ascending=False)
        .drop_duplicates(subset=["Título"])
        .drop(columns=["_score"])
    )

    match_num = re.search(r"\b(\d+)\b", pregunta)
    if match_num and int(match_num.group(1)) <= 20:
        top_n = int(match_num.group(1))

    return df.head(top_n)
