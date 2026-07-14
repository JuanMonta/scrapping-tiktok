"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 13_cerebro_bi.py
DESCRIPCIÓN:
    Motor de Inteligencia de Negocios, Enrutamiento y Graficación Estática.
    Conecta MariaDB con el modelo local de Embeddings y transforma
    las consultas en DataFrames de Pandas y gráficos de Plotly.
=============================================================================
"""

import json
import numpy as np
import pandas as pd
import plotly.express as px
import pymysql
from sentence_transformers import SentenceTransformer
import config

MODELO_EMBEDDINGS = "paraphrase-multilingual-MiniLM-L12-v2"


def obtener_conexion():
    return pymysql.connect(
        host=config.BD_CONFIG["host"],
        port=config.BD_CONFIG["port"],
        user=config.BD_CONFIG["user"],
        password=config.BD_CONFIG["password"],
        database=config.BD_CONFIG["database"],
        charset=config.BD_CONFIG["charset"],
    )


def consulta_top_videos(metrica="vistas", limite=10):
    """Extrae un ranking cuantitativo desde MariaDB en formato Tabla Pandas"""
    columna_sql = "vistas"
    if "like" in metrica.lower():
        columna_sql = "likes"
    elif "comentar" in metrica.lower():
        columna_sql = "comentarios"
    elif "compart" in metrica.lower():
        columna_sql = "compartidos"

    conexion = obtener_conexion()
    query = f"""
        SELECT v.titulo AS Título, h.{columna_sql} AS Total, v.url_origen AS URL, v.fecha_publicacion_original AS Fecha
        FROM videos v
        JOIN historial_metricas h ON v.id_video = h.id_video
        WHERE h.dias_de_antiguedad = (
            SELECT MAX(h2.dias_de_antiguedad) FROM historial_metricas h2 WHERE h2.id_video = v.id_video
        )
        ORDER BY h.{columna_sql} DESC
        LIMIT %s;
    """
    df = pd.read_sql(query, conexion, params=(limite,))
    conexion.close()
    return df, columna_sql.capitalize()


def buscar_conceptos_semanticos(pregunta, top_n=5):
    """Busca significados dentro de las transcripciones de Whisper"""
    modelo = SentenceTransformer(MODELO_EMBEDDINGS)
    conexion = obtener_conexion()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT e.id_video, v.titulo, v.url_origen, e.texto_fragmento, e.vector_json 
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

    for id_video, titulo, url, fragmento, vec_str in filas:
        vector_bd = np.array(json.loads(vec_str))
        similitud = np.dot(vector_consulta, vector_bd) / (
            np.linalg.norm(vector_consulta) * np.linalg.norm(vector_bd)
        )

        resultados.append(
            {
                "Similitud": f"{round(float(similitud) * 100, 1)}%",
                "Título": titulo,
                "Fragmento de Audio Detectado": fragmento,
                "URL": url,
                "_score": float(similitud),  # Oculto para ordenar
            }
        )

    df = pd.DataFrame(resultados)
    df = (
        df.sort_values(by="_score", ascending=False)
        .drop(columns=["_score"])
        .head(top_n)
    )
    return df


# =============================================================================
# MOTOR DE GRAFICACIÓN UNIVERSAL (SIN IA)
# =============================================================================
def generar_grafico_seguro(df, tipo_grafico="barras"):
    """
    Recibe un DataFrame y el tipo de gráfico deseado.
    Retorna un objeto Figure de Plotly blindado y listo para Streamlit.
    """
    if df is None or df.empty or len(df.columns) < 2:
        return None

    # Hacemos una copia para no alterar el DataFrame original que se muestra en la tabla
    df_plot = df.copy()

    columnas = df_plot.columns.tolist()
    col_etiqueta = columnas[0]  # Eje de nombres o fechas
    col_valor = columnas[1]  # Eje cuantitativo / métrica

    # 1. BLINDAJE DE TIPOS: Forzamos que el valor sea numérico
    try:
        df_plot[col_valor] = pd.to_numeric(df_plot[col_valor], errors="coerce")
    except Exception:
        pass

    # Eliminamos filas que hayan quedado en NaN o 0 tras la conversión para evitar gráficos vacíos
    df_plot = df_plot.dropna(subset=[col_valor])
    if df_plot.empty:
        return None

    # Paleta Hexadecimal para gráficos de plotty
    paleta_discreta = [
        "#00F2FE",
        "#4FACFE",
        "#00C6FF",
        "#0072FF",
        "#00E1FD",
        "#26D0CE",
        "#0A4D68",
        "#088395",
    ]
    gradiente_continuo = ["#0A4D68", "#088395", "#00C6FF", "#00F2FE"]

    fig = None

    try:
        if tipo_grafico == "barras":
            # Si el texto de las etiquetas es muy largo, las dibujamos en horizontal por UX
            longitud_maxima = df_plot[col_etiqueta].astype(str).str.len().max()
            orientacion = "h" if longitud_maxima > 25 else "v"

            if orientacion == "h":
                fig = px.bar(
                    df_plot,
                    x=col_valor,
                    y=col_etiqueta,
                    color=col_valor,
                    orientation="h",
                    color_continuous_scale=gradiente_continuo,
                )
            else:
                fig = px.bar(
                    df_plot,
                    x=col_etiqueta,
                    y=col_valor,
                    color=col_valor,
                    color_continuous_scale=gradiente_continuo,
                )

        elif tipo_grafico == "pastel":
            fig = px.pie(
                df_plot,
                names=col_etiqueta,
                values=col_valor,
                hole=0.3,
                color_discrete_sequence=paleta_discreta,
            )

        elif tipo_grafico == "linea":
            fig = px.line(
                df_plot, x=col_etiqueta, y=col_valor, markers=True, line_shape="spline"
            )
            fig.update_traces(line=dict(color="#00F2FE", width=3))

        elif tipo_grafico == "dispersion":
            fig = px.scatter(
                df_plot,
                x=col_etiqueta,
                y=col_valor,
                size=col_valor,
                color=col_valor,
                color_continuous_scale=gradiente_continuo,
            )

        elif tipo_grafico == "histograma":
            fig = px.histogram(
                df_plot,
                x=col_etiqueta,
                y=col_valor,
                color_discrete_sequence=["#00F2FE"],
            )

        if fig:
            fig.update_layout(
                template="plotly_dark", margin=dict(l=20, r=20, t=30, b=20)
            )

    except Exception as e:
        print(f"⚠️ Error generando gráfico estático de '{tipo_grafico}': {e}")
        return None

    return fig


# =============================================================================
# PUENTE DE COMPATIBILIDAD PARA APP_BI.PY (Simulador de Ruteo sin IA)
# =============================================================================
def razonar_y_ejecutar(pregunta_usuario):
    """
    Imita la firma de Qwen para poder usar este script en app_bi.py
    reemplazando únicamente la línea del import.
    """
    pregunta = pregunta_usuario.lower()

    # Detectar qué gráfico quiere el usuario por palabras clave
    tipo_grafico = "tabla"
    for g in ["barras", "pastel", "linea", "tabla", "dispersion", "histograma"]:
        if g in pregunta:
            tipo_grafico = g

    # Detectar límite de números
    limite = 10
    for n in [3, 5, 10, 15, 20, 30]:
        if str(n) in pregunta:
            limite = n

    # 1. Ruteo Cuantitativo (Métricas)
    if any(
        w in pregunta
        for w in [
            "top",
            "ranking",
            "mas",
            "más",
            "vistas",
            "likes",
            "comentarios",
            "compartidos",
        ]
    ):
        metrica = "vistas"
        if "like" in pregunta:
            metrica = "likes"
        elif "comentar" in pregunta:
            metrica = "comentarios"
        elif "compart" in pregunta:
            metrica = "compartidos"

        df, nom_metrica = consulta_top_videos(metrica=metrica, limite=limite)
        return {
            "intencion": "SQL",
            "explicacion": (
                f"Aquí tienes el Top {len(df)} por **{nom_metrica}** (Generado por"
                " motor rápido sin IA):"
            ),
            "data": df,
            "tipo_grafico": (tipo_grafico if tipo_grafico != "tabla" else "barras"),
        }

    # 2. Ruteo Semántico (Whisper)
    else:
        df_sem = buscar_conceptos_semanticos(pregunta_usuario, top_n=limite)
        return {
            "intencion": "SEMANTICO",
            "explicacion": (f"Búsqueda semántica rápida para: *'{pregunta_usuario}'*"),
            "data": df_sem,
            "tipo_grafico": "tabla",
        }
