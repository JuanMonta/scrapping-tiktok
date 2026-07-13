"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 10_generador_embeddings.py
ORDEN DE EJECUCIÓN: Quinto (Flujo de Producción)

DESCRIPCIÓN:
    Lee las transcripciones de Whisper pendientes en MariaDB, divide el texto
    en párrafos lógicos y utiliza 'sentence-transformers' para generar
    vectores semánticos de 384 dimensiones, guardándolos como JSON en la base de datos.
=============================================================================
"""

import json
import pymysql
from sentence_transformers import SentenceTransformer
import config

# Nombre exacto del modelo optimizado para multilingüe/español
MODELO_EMBEDDINGS = "paraphrase-multilingual-MiniLM-L12-v2"


def obtener_conexion_bd():
    return pymysql.connect(
        host=config.BD_CONFIG["host"],
        port=config.BD_CONFIG["port"],
        user=config.BD_CONFIG["user"],
        password=config.BD_CONFIG["password"],
        database=config.BD_CONFIG["database"],
        charset=config.BD_CONFIG["charset"],
        autocommit=True,
    )


def generar_vectores_semanticos():
    print(f"🤖 Cargando modelo de Inteligencia Semántica ('{MODELO_EMBEDDINGS}')...")
    print("   (La primera vez tomará unos segundos en cargar a la memoria RAM)...")
    modelo = SentenceTransformer(MODELO_EMBEDDINGS)
    print("✅ Modelo semántico cargado y listo para razonar.\n")

    conexion = obtener_conexion_bd()
    cursor = conexion.cursor()

    # 1. Buscar videos transcribidos que AÚN NO tienen registros en la tabla de embeddings
    cursor.execute("""
        SELECT v.id_video, v.transcripcion_whisper 
        FROM videos v
        LEFT JOIN embeddings_videos e ON v.id_video = e.id_video
        WHERE v.transcripcion_whisper IS NOT NULL 
          AND v.transcripcion_whisper != '' 
          AND e.id_video IS NULL
        GROUP BY v.id_video;
    """)
    videos_pendientes = cursor.fetchall()

    if not videos_pendientes:
        print("☕ No hay videos nuevos pendientes de vectorizar. Todo está al día.")
        cursor.close()
        conexion.close()
        return

    print(
        f"🎯 Se encontraron {len(videos_pendientes)} videos listos para ser procesados semánticamente.\n"
    )

    total_parrafos_vectorizados = 0

    for index, (id_video, transcripcion) in enumerate(videos_pendientes):
        print(
            f"[{index + 1}/{len(videos_pendientes)}] 🧠 Vectorizando video ID: {id_video}..."
        )

        # 2. Dividir la transcripción por párrafos (separados por doble salto de línea que hizo Whisper)
        parrafos = [p.strip() for p in transcripcion.split("\n\n") if p.strip()]

        if not parrafos:
            continue

        try:
            # 3. La magia de la IA: Convertir la lista de textos en una matriz de vectores matemáticos
            # Esto genera un arreglo de forma (cantidad_parrafos, 384)
            matriz_vectores = modelo.encode(parrafos, show_progress_bar=False)

            # 4. Insertar cada párrafo y su coordenada en MariaDB
            for num_p, texto_p in enumerate(parrafos):
                vector_lista = matriz_vectores[
                    num_p
                ].tolist()  # Convertir de array de numpy a lista de Python
                vector_json = json.dumps(vector_lista)  # Serializar a string JSON

                cursor.execute(
                    """
                    INSERT INTO embeddings_videos (id_video, num_parrafo, texto_fragmento, vector_json)
                    VALUES (%s, %s, %s, %s);
                """,
                    (id_video, num_p, texto_p, vector_json),
                )

                total_parrafos_vectorizados += 1

            print(f"  --> ✅ ¡{len(parrafos)} fragmentos semánticos guardados en BD!")

        except Exception as e:
            print(f"  --> ❌ Error al procesar el video {id_video}: {e}")

    cursor.close()
    conexion.close()
    print("\n" + "=" * 60)
    print(f"🎉 ¡Proceso completado con éxito!")
    print(f"📊 Videos analizados: {len(videos_pendientes)}")
    print(
        f"🧩 Fragmentos conceptuales inyectados en MariaDB: {total_parrafos_vectorizados}"
    )
    print("=" * 60)


if __name__ == "__main__":
    generar_vectores_semanticos()
