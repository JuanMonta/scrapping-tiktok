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
import sys

import pymysql
import whisper

import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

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
    if not os.path.exists(config.DIR_VIDEOS_SCRAP):
        print(f"[ERROR] No existe la carpeta raíz '{config.DIR_VIDEOS_SCRAP}'.")
        return

    print(
        f"🔌 Conectando a {config.MOTOR_BD} para verificar transcripciones pendientes..."
    )
    try:
        conexion = obtener_conexion_bd()
    except pymysql.Error as e:
        print(f"\n[ERROR] No se pudo conectar a {config.MOTOR_BD}: {e}")
        print("Verifica que MariaDB esté activo y la configuración de BD_CONFIG.")
        return

    cursor = conexion.cursor()
    try:
        audios_totales = 0
        pendientes = []

        # Recorremos todas las subcarpetas buscando archivos de audio
        for root, dirs, files in os.walk(config.DIR_VIDEOS_SCRAP):
            if config.NOMBRE_AUDIO_PROCESADO not in files:
                continue
            audios_totales += 1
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
                    f"  ⚠️ El vídeo {video_id} no está registrado en la tabla `videos`. Saltando..."
                )
                continue
            if fila[0] is not None and fila[0].strip():
                continue

            pendientes.append((video_id, ruta_audio))

        if not pendientes:
            print("☕ No hay audios pendientes de transcripción.")
            return

        # 2. El modelo solo se carga si hay trabajo real (ahorra memoria y tiempo)
        print(
            f"🤖 Cargando modelo Whisper ('{config.MODELO_WHISPER}')... Por favor, espera."
        )
        try:
            modelo = whisper.load_model(config.MODELO_WHISPER)
        except (RuntimeError, ValueError, OSError) as e:
            print(f"\n[ERROR] No se pudo cargar el modelo Whisper: {e}")
            print("Revisa que tengas el modelo descargado o conexión para bajarlo.")
            return
        print("✅ Modelo cargado correctamente.\n")

        procesados = 0
        for index, (video_id, ruta_audio) in enumerate(pendientes, 1):
            print(
                f"[{index}/{len(pendientes)}] 🎙️ Procesando audio con IA para el vídeo ID: {video_id}..."
            )

            try:
                # 3. Ejecutar la transcripción con Whisper
                resultado = modelo.transcribe(
                    ruta_audio, language=config.IDIOMA_WHISPER
                )

                # 4. Formateo de párrafos limpios
                parrafos = []
                parrafo_actual = ""

                for segmento in resultado.get("segments", []):
                    texto_segmento = segmento.get("text", "").strip()
                    if not texto_segmento:
                        continue
                    parrafo_actual = (parrafo_actual + " " + texto_segmento).strip()

                    if (
                        texto_segmento.endswith((".", "?", "!"))
                        and len(parrafo_actual) > config.LONGITUD_MIN_PARRAFO
                    ):
                        parrafos.append(parrafo_actual)
                        parrafo_actual = ""

                if parrafo_actual:
                    parrafos.append(parrafo_actual)

                texto_transcrito_formateado = "\n\n".join(parrafos).strip()

                # Si la transcripción quedó vacía, no contaminamos la BD
                if not texto_transcrito_formateado:
                    print(
                        "  --> ⚠️ Transcripción vacía (audio sin voz reconocible). Se omite."
                    )
                    continue

                # 5. INYECCIÓN DIRECTA EN MARIADB
                cursor.execute(
                    """
                    UPDATE videos 
                    SET transcripcion_whisper = %s 
                    WHERE id_video = %s;
                """,
                    (texto_transcrito_formateado, video_id),
                )

                print(
                    "  --> ✅ ¡Transcripción guardada directamente en la tabla `videos`!"
                )
                procesados += 1

            except (RuntimeError, ValueError, OSError, pymysql.Error) as e:
                print(f"  --> ❌ Error transcribiendo el archivo {video_id}: {e}")

    finally:
        cursor.close()
        conexion.close()

    print(
        f"\n🎉 ¡Proceso finalizado! Se verificaron {audios_totales} audios y se transcribieron {procesados} nuevos en {config.MOTOR_BD}."
    )


if __name__ == "__main__":
    try:
        iniciar_transcripcion_pipeline()
    except KeyboardInterrupt:
        print("\n⏹️ Ejecución interrumpida por el usuario (Ctrl+C).")
        print("Los audios pendientes se transcribirán en la próxima ejecución.")
        raise SystemExit(130) from None
