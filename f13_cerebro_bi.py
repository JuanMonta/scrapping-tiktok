"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 13_cerebro_bi.py
DESCRIPCIÓN:
    Motor de Inteligencia de Negocios y Enrutamiento.
    Conecta MariaDB con el modelo local de Embeddings y transforma
    las consultas en DataFrames de Pandas listos para visualización gráfica.
=============================================================================
"""

import json
import pymysql
import pandas as pd
import numpy as np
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
