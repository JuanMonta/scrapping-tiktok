"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 12_test_buscador.py
DESCRIPCIÓN:
    Prueba de concepto del buscador semántico. Toma una consulta en lenguaje
    natural, la convierte en vector y calcula la similitud del coseno contra
    todos los vectores guardados en MariaDB para encontrar las mejores coincidencias.
=============================================================================
"""

import json
import pymysql
import numpy as np
from sentence_transformers import SentenceTransformer
import config

MODELO_EMBEDDINGS = config.MODELO_EMBEDDINGS


def buscar_por_concepto(consulta_usuario, top_n=3):
    print(f"🔌 Conectando a MariaDB y cargando modelo semántico...")
    modelo = SentenceTransformer(MODELO_EMBEDDINGS)

    conexion = pymysql.connect(
        host=config.BD_CONFIG["host"],
        port=config.BD_CONFIG["port"],
        user=config.BD_CONFIG["user"],
        password=config.BD_CONFIG["password"],
        database=config.BD_CONFIG["database"],
        charset=config.BD_CONFIG["charset"],
    )
    cursor = conexion.cursor()

    # 1. Traer todos los fragmentos y vectores de MariaDB a la memoria RAM
    cursor.execute("""
        SELECT e.id_video, v.titulo, v.url_origen, e.texto_fragmento, e.vector_json 
        FROM embeddings_videos e
        JOIN videos v ON e.id_video = v.id_video;
    """)
    filas = cursor.fetchall()
    cursor.close()
    conexion.close()

    if not filas:
        print(
            "❌ No hay vectores en la base de datos. Ejecuta primero '10_generador_embeddings.py'."
        )
        return

    # 2. Convertir tu pregunta a coordenadas matemáticas (Vector de 384 dimensiones)
    print(f"\n🧠 Razonando consulta: '{consulta_usuario}'...\n")
    vector_consulta = modelo.encode([consulta_usuario])[0]

    # 3. Calcular Similitud del Coseno usando matemáticas matriciales rápidas (NumPy)
    resultados_con_puntuacion = []

    for id_video, titulo, url, fragmento, vec_str in filas:
        vector_bd = np.array(json.loads(vec_str))

        # Fórmula de Similitud del Coseno: (A · B) / (||A|| * ||B||)
        similitud = np.dot(vector_consulta, vector_bd) / (
            np.linalg.norm(vector_consulta) * np.linalg.norm(vector_bd)
        )

        resultados_con_puntuacion.append(
            {
                "puntuacion": round(
                    float(similitud) * 100, 2
                ),  # Porcentaje de similitud
                "titulo": titulo,
                "url": url,
                "fragmento": fragmento,
            }
        )

    # 4. Ordenar de mayor similitud a menor y tomar los mejores (Top N)
    resultados_ordenados = sorted(
        resultados_con_puntuacion, key=lambda x: x["puntuacion"], reverse=True
    )[:top_n]

    print("=" * 70)
    print(f"🎯 RESULTADOS MÁS CERCANOS AL CONCEPTO PEDIDO (TOP {top_n}):")
    print("=" * 70)

    for r in resultados_ordenados:
        print(f"⭐ Coincidencia: {r['puntuacion']}%")
        print(f"📺 Título: {r['titulo']}")
        print(f"🔗 URL: {r['url']}")
        print(f"💬 Fragmento detectado: \"{r['fragmento']}\"")
        print("-" * 70)


if __name__ == "__main__":
    # ¡Prueba cambiar esta pregunta por lo que se te ocurra que hayan dicho en tus videos!
    buscar_por_concepto("mejor pc que puedo comprar para este año", top_n=3)
