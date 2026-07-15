"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 08_transcriptor_whisper.py
ORDEN DE EJECUCIÓN: Cuarto (Flujo de Producción)

DESCRIPCIÓN:
    Escanea la carpeta 'videos_tiktok_scrap', localiza los audios MP3,
    identifica el ID del vídeo según el nombre de su carpeta contenedora e
    inyecta las transcripciones formateadas en párrafos directamente a MariaDB.
=============================================================================
"""

import os
import whisper
import pymysql
import config

if os.path.exists(config.CARPETA_FFMPEG):
    os.environ["PATH"] += os.path.pathsep + config.CARPETA_FFMPEG
else:
    print(f"[ALERTA] No se encontró la carpeta de FFmpeg en: {config.CARPETA_FFMPEG}")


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


def iniciar_transcripcion_pipeline():
    print(
        f"🤖 Cargando modelo Whisper ('{config.MODELO_WHISPER}')... Por favor, espera."
    )
    modelo = whisper.load_model(config.MODELO_WHISPER)
    print("✅ Modelo cargado correctamente.\n")

    if not os.path.exists(config.DIR_VIDEOS_SCRAP):
        print(f"[ERROR] No existe la carpeta raíz '{config.DIR_VIDEOS_SCRAP}'.")
        return

    print(
        f"🔌 Conectando a {config.MOTOR_BD} para verificar transcripciones pendientes..."
    )
    conexion = obtener_conexion_bd()
    cursor = conexion.cursor()

    encontrados = 0
    procesados = 0

    # Recorremos todas las subcarpetas buscando archivos de audio
    for root, dirs, files in os.walk(config.DIR_VIDEOS_SCRAP):
        if config.NOMBRE_AUDIO_PROCESADO in files:
            encontrados += 1
            ruta_audio = os.path.join(root, config.NOMBRE_AUDIO_PROCESADO)

            # 💡 EL TRUCO DE LA ARQUITECTURA: El nombre de la carpeta actual ES el id_video
            video_id = os.path.basename(root)

            # 1. CONSULTA SQL RÁPIDA: ¿Este vídeo ya fue transcrito en la base de datos?
            cursor.execute(
                "SELECT transcripcion_whisper FROM videos WHERE id_video = %s;",
                (video_id,),
            )
            fila = cursor.fetchone()

            # Si el vídeo no existe en la tabla o ya tiene texto, lo saltamos
            if not fila:
                print(
                    f"[{encontrados}] ⚠️ El vídeo {video_id} no está registrado en la tabla `videos`. Saltando..."
                )
                continue
            if fila[0] is not None and fila[0].strip() != "":
                continue

            print(
                f"[{encontrados}] 🎙️ Procesando audio con IA para el vídeo ID: {video_id}..."
            )

            try:
                # 2. Ejecutar la transcripción con Whisper
                resultado = modelo.transcribe(
                    ruta_audio, language=config.IDIOMA_WHISPER
                )

                # 3. Formateo de párrafos limpios
                parrafos = []
                parrafo_actual = ""

                for segmento in resultado.get("segments", []):
                    texto_segmento = segmento["text"].strip()
                    if parrafo_actual:
                        parrafo_actual += " " + texto_segmento
                    else:
                        parrafo_actual = texto_segmento

                    if (
                        texto_segmento.endswith((".", "?", "!"))
                        and len(parrafo_actual) > config.LONGITUD_MIN_PARRAFO
                    ):
                        parrafos.append(parrafo_actual)
                        parrafo_actual = ""

                if parrafo_actual:
                    parrafos.append(parrafo_actual)

                texto_transcrito_formateado = "\n\n".join(parrafos)

                # 4. INYECCIÓN DIRECTA EN MARIADB
                cursor.execute(
                    """
                    UPDATE videos 
                    SET transcripcion_whisper = %s 
                    WHERE id_video = %s;
                """,
                    (texto_transcrito_formateado, video_id),
                )

                print(
                    f"  --> ✅ ¡Transcripción guardada directamente en la tabla `videos`!"
                )
                procesados += 1

            except Exception as e:
                print(f"  --> ❌ Error transcribiendo el archivo {video_id}: {e}")

    cursor.close()
    conexion.close()
    print(
        f"\n🎉 ¡Proceso finalizado! Se verificaron {encontrados} audios y se transcribieron {procesados} nuevos en {config.MOTOR_BD}."
    )


if __name__ == "__main__":
    iniciar_transcripcion_pipeline()
