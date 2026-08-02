"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 07_procesador_videos.py
ORDEN DE EJECUCIÓN: Tercero (Flujo de Producción)

DESCRIPCIÓN:
    Lee URLs pendientes de 'cola_enlaces' y candidatos a actualización de 'videos'.
    Procesa con yt-dlp, gestiona videos caídos o baneados (cambiando su estado)
    y elimina los enlaces de la cola de trabajo apenas son procesados.
=============================================================================
"""

import os
import random
import re
import shutil
import sys
import time
from datetime import datetime

import pymysql
import yt_dlp

import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

os.makedirs(config.DIR_VIDEOS_SCRAP, exist_ok=True)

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


def extraer_id_de_url(url):
    match = re.search(r"/video/(\d+)", url)
    return match.group(1) if match else None


def procesar_videos():
    print(f"🔌 Conectando a {config.MOTOR_BD} para buscar trabajo pendiente...")

    try:
        conexion = obtener_conexion_bd()
    except pymysql.Error as e:
        print(f"\n[ERROR] No se pudo conectar a {config.MOTOR_BD}: {e}")
        print("Verifica que MariaDB esté activo y la configuración de BD_CONFIG.")
        return

    cursor = conexion.cursor()
    try:
        # Obtener URLs nuevas esperando en la cola
        cursor.execute("SELECT url, fuente_origen FROM cola_enlaces;")
        filas_cola = cursor.fetchall()
        urls_cola = [fila[0] for fila in filas_cola]
        fuente_por_url = {fila[0]: (fila[1] or "desconocido") for fila in filas_cola}

        # Obtener videos antiguos ACTIVOS que necesitan actualización de métricas (>= 7 días)
        cursor.execute(
            """
            SELECT v.url_origen 
            FROM videos v
            LEFT JOIN historial_metricas h ON v.id_video = h.id_video
            WHERE v.estado = 'ACTIVO'
            GROUP BY v.id_video, v.url_origen, v.fecha_primer_scraping
            HAVING DATEDIFF(CURDATE(), DATE(COALESCE(MAX(h.fecha_revision), v.fecha_primer_scraping))) >= %s;
        """,
            (config.DIAS_PARA_ACTUALIZAR_METRICAS,),
        )
        urls_actualizar = [fila[0] for fila in cursor.fetchall()]

        # Unificar lista de trabajo
        enlaces_totales = list(set(urls_cola + urls_actualizar))

        if not enlaces_totales:
            print(
                "☕ No hay videos nuevos en cola ni videos activos pendientes de actualización hoy."
            )
            return

        print(
            f"🎯 Trabajo programado: {len(urls_cola)} nuevos en cola | {len(urls_actualizar)} para actualizar.\n"
        )

        contador_peticiones_reales = 0
        lote_aleatorio_objetivo = random.randint(
            config.LOTE_TAMANO_MIN, config.LOTE_TAMANO_MAX
        )

        for index, url in enumerate(enlaces_totales):
            video_id = extraer_id_de_url(url)
            if not video_id:
                # Si la URL es inválida, la borramos de la cola por limpieza
                cursor.execute("DELETE FROM cola_enlaces WHERE url = %s;", (url,))
                continue

            ahora = datetime.now().astimezone()
            fecha_hoy_str = ahora.strftime("%Y-%m-%d")

            # Verificar si ya existe en la tabla principal `videos`
            cursor.execute(
                "SELECT DATE(fecha_primer_scraping) FROM videos WHERE id_video = %s;",
                (video_id,),
            )
            fila_bd = cursor.fetchone()

            es_nuevo = fila_bd is None
            dias_pasados = None
            if not es_nuevo and fila_bd[0] is not None:
                dias_pasados = (ahora.date() - fila_bd[0]).days

            if es_nuevo:
                print(f"[{index + 1}/{len(enlaces_totales)}] 📥 NUEVO DE COLA: {url}")
            else:
                print(
                    f"[{index + 1}/{len(enlaces_totales)}] 🔄 ACTUALIZANDO (Día {dias_pasados or 0}): {url}"
                )

            carpeta_fecha = ahora.strftime("%Y-%m-%d")
            ruta_directorio = os.path.join(
                config.DIR_VIDEOS_SCRAP, carpeta_fecha, video_id
            )
            os.makedirs(ruta_directorio, exist_ok=True)

            opciones_ydl = {
                "quiet": True,
                "no_warnings": True,
                "extract_flat": False,
                "ignoreerrors": True,
                "retries": 2,
                "fragment_retries": 2,
                "ffmpeg_location": config.CARPETA_FFMPEG,
                "getcomments": es_nuevo,
                "max_comments": config.MAX_COMENTARIOS_YTDLP,
            }

            if es_nuevo:
                opciones_ydl["format"] = "bestaudio/best[acodec!=none]/best"
                opciones_ydl["postprocessors"] = [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }
                ]
                opciones_ydl["outtmpl"] = os.path.join(
                    ruta_directorio,
                    config.NOMBRE_AUDIO_PROCESADO.replace(".mp3", "") + ".%(ext)s",
                )
                # NOTA: NO usar 'skip_download=True' aquí: impediría descargar el
                # audio y que FFmpeg lo convierta a MP3 (08 no tendría qué transcribir).

            try:
                with yt_dlp.YoutubeDL(opciones_ydl) as ydl:
                    info_video = ydl.extract_info(url, download=es_nuevo)
                    # =================================================================
                    # 🛑 MANEJO DE VIDEOS CAÍDOS, BORRADOS O BANEADOS POR TIKTOK
                    # =================================================================
                    if not info_video:
                        print(
                            "  --> ⚠️ [ALERTA] El video ya no está disponible, fue borrado o privado."
                        )
                        if es_nuevo:
                            # Registramos el fantasma para saber que se detectó pero cayó
                            cursor.execute(
                                """
                                INSERT IGNORE INTO videos (id_video, url_origen, titulo, estado, fecha_primer_scraping)
                                VALUES (%s, %s, '[ELIMINADO / PRIVADO]', 'CAIDO_O_PRIVADO', %s);
                            """,
                                (video_id, url, ahora.strftime("%Y-%m-%d %H:%M:%S")),
                            )
                        else:
                            # Si era antiguo, cambiamos su estado para NO volver a revisarlo jamás
                            cursor.execute(
                                "UPDATE videos SET estado = 'CAIDO_O_PRIVADO' WHERE id_video = %s;",
                                (video_id,),
                            )
                            print(
                                "  --> 🔒 Estado actualizado a 'CAIDO_O_PRIVADO' en BD."
                            )

                        # Borramos de la cola transaccionalmente y pasamos al siguiente
                        cursor.execute("DELETE FROM cola_enlaces WHERE url = %s;", (url,))
                        continue
                    # =================================================================

                    # 🆕 VERIFICACIÓN: el MP3 debe existir antes de dar el video por procesado.
                    # Con 'ignoreerrors=True' yt-dlp no lanza excepción si el post-procesador
                    # falla (ej. formato descargado sin pista de audio). Detectamos ese caso
                    # para no insertar un video que 08 jamás podría transcribir.
                    ruta_mp3 = os.path.join(
                        ruta_directorio, config.NOMBRE_AUDIO_PROCESADO
                    )
                    if es_nuevo and not os.path.exists(ruta_mp3):
                        print(
                            "  --> ⚠️ No se generó audio.mp3 (el formato descargado no tenía "
                            "pista de audio). Se limpia el parcial y el enlace queda en la "
                            "cola para reintentar en la próxima ejecución."
                        )
                        shutil.rmtree(ruta_directorio, ignore_errors=True)
                        continue
                    # =================================================================

                    vistas = info_video.get("view_count", 0) or 0
                    likes = info_video.get("like_count", 0) or 0
                    comentarios_cnt = info_video.get("comment_count", 0) or 0
                    compartidos = (
                        info_video.get("share_count", 0)
                        or info_video.get("repost_count", 0)
                        or 0
                    )
                    guardados = info_video.get("collect_count", 0) or 0

                    if es_nuevo:
                        fecha_raw = str(info_video.get("upload_date", ""))
                        if len(fecha_raw) == 8 and fecha_raw.isdigit():
                            fecha_limpia = (
                                f"{fecha_raw[:4]}-{fecha_raw[4:6]}-{fecha_raw[6:8]}"
                            )
                            fecha_dt_sql = f"{fecha_limpia} 00:00:00"
                        else:
                            fecha_limpia = (
                                config.FECHA_FALLBACK_SQL
                            )  # Fecha de respaldo en caso de error
                            fecha_dt_sql = None

                        cursor.execute(
                            """
                            INSERT IGNORE INTO videos (
                                id_video, url_origen, titulo, descripcion, duracion_segundos,
                                musica_cancion, musica_artista, fecha_publicacion_original, fecha_publicacion_dt,
                                fecha_primer_scraping, fuente_origen, estado
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'ACTIVO')
                        """,
                            (
                                video_id,
                                url,
                                info_video.get("title", "Sin título"),
                                info_video.get("description", ""),
                                info_video.get("duration", 0),
                                info_video.get("track", "Desconocido"),
                                info_video.get("artist", "Desconocido"),
                                fecha_limpia,
                                fecha_dt_sql,
                                ahora.strftime("%Y-%m-%d %H:%M:%S"),
                                fuente_por_url.get(url, "desconocido"),
                            ),
                        )

                        cursor.execute(
                            """
                            INSERT INTO historial_metricas (id_video, fecha_revision, dias_de_antiguedad, vistas, likes, comentarios, compartidos, guardados)
                            VALUES (%s, %s, 0, %s, %s, %s, %s, %s)
                        """,
                            (
                                video_id,
                                fecha_hoy_str,
                                vistas,
                                likes,
                                comentarios_cnt,
                                compartidos,
                                guardados,
                            ),
                        )

                        comentarios_raw = info_video.get("comments", [])
                        if comentarios_raw:
                            print(
                                f"  💬 Guardando {len(comentarios_raw[:config.LIMITE_COMENTARIOS_BD])} comentarios top en {config.MOTOR_BD}..."
                            )
                            for comm in comentarios_raw[: config.LIMITE_COMENTARIOS_BD]:
                                id_comm = str(
                                    comm.get("id")
                                    or f"comm_{random.randint(100000, 999999)}"
                                )
                                texto_comm = comm.get("text", "").strip()
                                likes_comm = comm.get("like_count", 0) or 0
                                fecha_comm = str(
                                    comm.get("timestamp", "")
                                    or comm.get("time_text", "")
                                )
                                if texto_comm:
                                    cursor.execute(
                                        """
                                        INSERT IGNORE INTO comentarios (id_comentario, id_video, texto, likes, fecha_publicacion)
                                        VALUES (%s, %s, %s, %s, %s)
                                    """,
                                        (
                                            id_comm,
                                            video_id,
                                            texto_comm,
                                            likes_comm,
                                            fecha_comm,
                                        ),
                                    )

                        print(f"  --> ✅ ¡Video insertado en {config.MOTOR_BD} con éxito!")

                    elif dias_pasados is not None:
                        cursor.execute(
                            """
                            INSERT INTO historial_metricas (id_video, fecha_revision, dias_de_antiguedad, vistas, likes, comentarios, compartidos, guardados)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                            (
                                video_id,
                                fecha_hoy_str,
                                dias_pasados,
                                vistas,
                                likes,
                                comentarios_cnt,
                                compartidos,
                                guardados,
                            ),
                        )
                        print(
                            f"  --> ✅ ¡Historial actualizado (Día {dias_pasados}) en {config.MOTOR_BD}!"
                        )

                    # LIMPIEZA TRANSACCIONAL: Borramos el enlace de la cola apenas se procesó bien
                    cursor.execute("DELETE FROM cola_enlaces WHERE url = %s;", (url,))

            except (
                yt_dlp.utils.DownloadError,
                yt_dlp.utils.PostProcessingError,
                pymysql.Error,
                OSError,
            ) as e:
                print(f"  --> ❌ Error al procesar: {e}")

            # RATE LIMITING
            if index < len(enlaces_totales) - 1:
                contador_peticiones_reales += 1
                if contador_peticiones_reales >= lote_aleatorio_objetivo:
                    tiempo_descanso = round(
                        random.uniform(config.PAUSA_LOTE_MIN, config.PAUSA_LOTE_MAX), 1
                    )
                    print(f"\n☕ [PAUSA DE LOTE] Descanso largo por {tiempo_descanso}s...")
                    time.sleep(tiempo_descanso)
                    contador_peticiones_reales = 0
                    lote_aleatorio_objetivo = random.randint(
                        config.LOTE_TAMANO_MIN, config.LOTE_TAMANO_MAX
                    )
                else:
                    tiempo_pausa = round(
                        random.uniform(
                            config.PAUSA_CORTESIA_MIN, config.PAUSA_CORTESIA_MAX
                        ),
                        1,
                    )
                    print(f"  ⏱️ (Esperando {tiempo_pausa}s...)")
                    time.sleep(tiempo_pausa)

        print("\n🎉 ¡Procesamiento finalizado! La cola de enlaces ha sido limpiada.")
    finally:
        cursor.close()
        conexion.close()


if __name__ == "__main__":
    try:
        procesar_videos()
    except KeyboardInterrupt:
        print("\n⏹️ Ejecución interrumpida por el usuario (Ctrl+C).")
        print("Conexión liberada. Los enlaces no procesados permanecen en la cola.")
        raise SystemExit(130) from None
