"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 10_generador_embeddings.py
ORDEN DE EJECUCIÓN: Quinto (Flujo de Producción)

DESCRIPCIÓN:
    Lee las transcripciones de Whisper pendientes en MariaDB, divide el texto
    en párrafos lógicos y utiliza 'sentence-transformers' para generar
    vectores semánticos de 384 dimensiones, guardándolos como JSON en la base de datos.

    DISEÑO A PRUEBA DE INTERRUPCIONES (Ctrl+C / fallos):
    Compara el número de embeddings guardados contra los párrafos esperados.
    Si un video quedó vectorizado a medias, borra los restos y lo rehace
    completo en la próxima ejecución. No se pierden párrafos jamás.
=============================================================================
"""

import json
import sys

import pymysql
from sentence_transformers import SentenceTransformer

import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Nombre exacto del modelo optimizado para multilingüe/español
MODELO_EMBEDDINGS = config.MODELO_EMBEDDINGS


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
    print(
        f"🔌 Conectando a {config.MOTOR_BD} para buscar transcripciones pendientes..."
    )
    try:
        conexion = obtener_conexion_bd()
    except pymysql.Error as e:
        print(f"\n[ERROR] No se pudo conectar a {config.MOTOR_BD}: {e}")
        print("Verifica que MariaDB esté activo y la configuración de BD_CONFIG.")
        return

    cursor = conexion.cursor()
    videos_pendientes = []
    total_parrafos_vectorizados = 0
    completado = False

    try:
        # 1. Todos los videos transcritos con su conteo actual de embeddings
        cursor.execute("""
            SELECT v.id_video, v.transcripcion_whisper, COUNT(e.id_embedding)
            FROM videos v
            LEFT JOIN embeddings_videos e ON v.id_video = e.id_video
            WHERE v.transcripcion_whisper IS NOT NULL
              AND v.transcripcion_whisper != ''
            GROUP BY v.id_video, v.transcripcion_whisper;
        """)
        filas = cursor.fetchall()

        # 2. Pendiente = embeddings incompletos (0 o parciales por una interrupción)
        for id_video, transcripcion, num_embeddings in filas:
            parrafos = [p.strip() for p in transcripcion.split("\n\n") if p.strip()]
            if not parrafos:
                continue
            if num_embeddings != len(parrafos):
                # Si quedó a medias (Ctrl+C o fallo), limpiamos los restos para rehacerlo completo
                if num_embeddings > 0:
                    cursor.execute(
                        "DELETE FROM embeddings_videos WHERE id_video = %s;",
                        (id_video,),
                    )
                videos_pendientes.append((id_video, parrafos))

        if not videos_pendientes:
            print("☕ No hay videos nuevos pendientes de vectorizar. Todo está al día.")
            return

        # 3. Solo cargamos el modelo si hay trabajo real (ahorra RAM y tiempo)
        print(
            f"🤖 Cargando modelo de Inteligencia Semántica ('{MODELO_EMBEDDINGS}')..."
        )
        print("   (La primera vez tomará unos segundos en cargar a la memoria RAM)...")
        try:
            modelo = SentenceTransformer(MODELO_EMBEDDINGS)
        except (OSError, RuntimeError, ValueError, ImportError) as e:
            print(f"\n[ERROR] No se pudo cargar el modelo semántico: {e}")
            print("Revisa la conexión o descarga previa del modelo.")
            return
        print("✅ Modelo semántico cargado y listo para razonar.\n")

        print(
            f"🎯 Se encontraron {len(videos_pendientes)} videos listos para ser procesados semánticamente.\n"
        )

        # 4. Vectorizar e insertar cada párrafo
        for index, (id_video, parrafos) in enumerate(videos_pendientes):
            print(
                f"[{index + 1}/{len(videos_pendientes)}] 🧠 Vectorizando video ID: {id_video}..."
            )
            try:
                matriz_vectores = modelo.encode(parrafos, show_progress_bar=False)

                for num_p, texto_p in enumerate(parrafos):
                    vector_lista = matriz_vectores[num_p].tolist()
                    vector_json = json.dumps(vector_lista)

                    cursor.execute(
                        """
                        INSERT INTO embeddings_videos (id_video, num_parrafo, texto_fragmento, vector_json)
                        VALUES (%s, %s, %s, %s);
                    """,
                        (id_video, num_p, texto_p, vector_json),
                    )
                    total_parrafos_vectorizados += 1

                print(
                    f"  --> ✅ ¡{len(parrafos)} fragmentos semánticos guardados en BD!"
                )
            except (RuntimeError, ValueError, TypeError, pymysql.Error, OSError) as e:
                print(f"  --> ❌ Error al procesar el video {id_video}: {e}")

        completado = True

    except KeyboardInterrupt:
        print("\n⏹️ Proceso interrumpido por el usuario (Ctrl+C).")
        print(
            f"  Fragmentos guardados hasta el momento: {total_parrafos_vectorizados}"
        )
        print(
            "  Los videos a medias se completarán automáticamente en la próxima ejecución."
        )
    finally:
        cursor.close()
        conexion.close()
        print("🔌 Conexión cerrada.")

    if completado:
        print("\n" + "=" * 60)
        print("🎉 ¡Proceso completado con éxito!")
        print(f"📊 Videos analizados: {len(videos_pendientes)}")
        print(
            f"🧩 Fragmentos conceptuales inyectados en MariaDB: {total_parrafos_vectorizados}"
        )
        print("=" * 60)


if __name__ == "__main__":
    generar_vectores_semanticos()
