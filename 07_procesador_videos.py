"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 07_procesador_videos.py
ORDEN DE EJECUCIÓN: Tercero (Flujo de Producción)

DESCRIPCIÓN:
    Lee 'enlaces_videos.txt', procesa cada URL con yt-dlp e inyecta toda la metadata,
    métricas longitudinales y los TOP 30 COMENTARIOS directamente en MariaDB.
    Guarda únicamente el archivo 'audio.mp3' en disco en una carpeta con el ID del vídeo.
=============================================================================
"""

import os
import time
import random
import re
from datetime import datetime
import yt_dlp
import pymysql
import config

os.makedirs(config.DIR_REGISTROS, exist_ok=True)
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
    if not os.path.exists(config.ARCHIVO_ENLACES):
        print(
            f"[ERROR] No se encontró '{config.ARCHIVO_ENLACES}'. Ejecuta '02_analizar_botin.py' primero."
        )
        return

    with open(config.ARCHIVO_ENLACES, "r", encoding="utf-8") as f:
        enlaces = [linea.strip() for linea in f if linea.strip()]

    if not enlaces:
        return

    print(f"🔌 Conectando a MariaDB para procesar {len(enlaces)} enlaces...")
    conexion = obtener_conexion_bd()
    cursor = conexion.cursor()

    contador_peticiones_reales = 0
    lote_aleatorio_objetivo = random.randint(
        config.LOTE_TAMANO_MIN, config.LOTE_TAMANO_MAX
    )

    for index, url in enumerate(enlaces):
        video_id = extraer_id_de_url(url)
        if not video_id:
            continue

        ahora = datetime.now()
        fecha_hoy_str = ahora.strftime("%Y-%m-%d")
        timestamp_actual = str(int(time.time()))

        # 1. CONSULTA SQL: ¿Existe el vídeo en MariaDB y cuándo fue revisado por última vez?
        cursor.execute(
            """
            SELECT DATE(v.fecha_primer_scraping), MAX(h.fecha_revision)
            FROM videos v
            LEFT JOIN historial_metricas h ON v.id_video = h.id_video
            WHERE v.id_video = %s
            GROUP BY v.id_video;
        """,
            (video_id,),
        )
        fila_bd = cursor.fetchone()

        es_nuevo = True
        hacer_actualizacion = False

        if fila_bd:
            es_nuevo = False
            fecha_primer_scrape = fila_bd[0]
            fecha_ultima_rev = fila_bd[1] or fecha_primer_scrape

            dias_pasados = (ahora.date() - fecha_ultima_rev).days

            if dias_pasados >= config.DIAS_PARA_ACTUALIZAR_METRICAS:
                hacer_actualizacion = True
                print(
                    f"\n[{index + 1}/{len(enlaces)}] 🔄 ACTUALIZANDO MÉTRICAS en BD: {url} (Pasaron {dias_pasados} días)"
                )
            else:
                faltan = config.DIAS_PARA_ACTUALIZAR_METRICAS - dias_pasados
                print(
                    f"\n[{index + 1}/{len(enlaces)}] ⏭️ [SALTADO] {video_id} - Faltan {faltan} días para actualizar."
                )
                continue
        else:
            print(f"\n[{index + 1}/{len(enlaces)}] 📥 NUEVO VIDEO DETECTADO: {url}")

        # 2. CONFIGURACIÓN DE RUTAS SIN JSON: Nombrando la carpeta con el ID del vídeo
        carpeta_fecha = ahora.strftime("%Y-%m-%d")
        ruta_directorio = os.path.join(config.DIR_VIDEOS_SCRAP, carpeta_fecha, video_id)
        os.makedirs(ruta_directorio, exist_ok=True)

        # 3. CONFIGURACIÓN DINÁMICA DE YT-DLP (Con extracción de comentarios incluida)
        opciones_ydl = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
            "ignoreerrors": True,
            "retries": 3,
            "fragment_retries": 3,
            "ffmpeg_location": config.CARPETA_FFMPEG,
            # 🆕 EXTRACCIÓN DE TOP COMENTARIOS ACTIVADA:
            "getcomments": es_nuevo,  # Solo extraemos comentarios la primera vez
            "max_comments": [30, 5, 0, 0],  # Top 30 comentarios, 5 respuestas
        }

        if es_nuevo:
            opciones_ydl["format"] = "bestaudio/best"
            opciones_ydl["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ]
            opciones_ydl["outtmpl"] = os.path.join(ruta_directorio, "audio.%(ext)s")
        else:
            opciones_ydl["skip_download"] = True

        try:
            with yt_dlp.YoutubeDL(opciones_ydl) as ydl:
                info_video = ydl.extract_info(url, download=es_nuevo)

                if not info_video:
                    print("  --> ⚠️ [OMITIDO] El vídeo ya no está disponible.")
                    continue

                vistas = info_video.get("view_count", 0) or 0
                likes = info_video.get("like_count", 0) or 0
                comentarios_cnt = info_video.get("comment_count", 0) or 0
                compartidos = (
                    info_video.get("share_count", 0)
                    or info_video.get("repost_count", 0)
                    or 0
                )

                if es_nuevo:
                    # A) INSERTAR EN TABLA PRINCIPAL `videos`
                    cursor.execute(
                        """
                        INSERT IGNORE INTO videos (
                            id_video, url_origen, titulo, descripcion, duracion_segundos,
                            musica_cancion, musica_artista, fecha_publicacion_original, fecha_primer_scraping
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                        (
                            video_id,
                            url,
                            info_video.get("title", "Sin título"),
                            info_video.get("description", ""),
                            info_video.get("duration", 0),
                            info_video.get("track", "Desconocido"),
                            info_video.get("artist", "Desconocido"),
                            str(info_video.get("upload_date", "")),
                            ahora.strftime("%Y-%m-%d %H:%M:%S"),
                        ),
                    )

                    # B) INSERTAR PRIMER HISTORIAL DE MÉTRICAS (Día 0)
                    cursor.execute(
                        """
                        INSERT INTO historial_metricas (id_video, fecha_revision, dias_de_antiguedad, vistas, likes, comentarios, compartidos)
                        VALUES (%s, %s, 0, %s, %s, %s, %s)
                    """,
                        (
                            video_id,
                            fecha_hoy_str,
                            vistas,
                            likes,
                            comentarios_cnt,
                            compartidos,
                        ),
                    )

                    # C) PROCESAR E INSERTAR LOS TOP 30 COMENTARIOS
                    comentarios_raw = info_video.get("comments", [])
                    if comentarios_raw:
                        print(
                            f"  💬 Guardando {len(comentarios_raw[:30])} comentarios top en MariaDB..."
                        )
                        for comm in comentarios_raw[:30]:
                            id_comm = str(
                                comm.get("id")
                                or f"comm_{random.randint(100000, 999999)}"
                            )
                            texto_comm = comm.get("text", "").strip()
                            likes_comm = comm.get("like_count", 0) or 0
                            fecha_comm = str(
                                comm.get("timestamp", "") or comm.get("time_text", "")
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

                    print(
                        "  --> ✅ ¡Vídeo, métricas iniciales, comentarios y MP3 guardados en BD y Disco!"
                    )

                elif hacer_actualizacion:
                    # D) ACTUALIZACIÓN LONGITUDINAL: Calcular días desde el primer scrape e insertar historial
                    dias_total = (ahora.date() - fila_bd[0]).days
                    cursor.execute(
                        """
                        INSERT INTO historial_metricas (id_video, fecha_revision, dias_de_antiguedad, vistas, likes, comentarios, compartidos)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                        (
                            video_id,
                            fecha_hoy_str,
                            dias_total,
                            vistas,
                            likes,
                            comentarios_cnt,
                            compartidos,
                        ),
                    )

                    print(
                        f"  --> ✅ ¡Historial de métricas actualizado para el Día {dias_total} en MariaDB!"
                    )

        except Exception as e:
            print(f"  --> ❌ Error al procesar en BD: {e}")

        # RATE LIMITING ANTIBOT
        if index < len(enlaces) - 1 and (es_nuevo or hacer_actualizacion):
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

    cursor.close()
    conexion.close()
    print("\n🎉 ¡Procesamiento completo y base de datos relacional sincronizada!")


if __name__ == "__main__":
    procesar_videos()
