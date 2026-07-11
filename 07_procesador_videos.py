"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 07_procesador_videos.py
ORDEN DE EJECUCIÓN: Tercero (Flujo de Producción)

DESCRIPCIÓN:
    Lee el archivo 'registros/enlaces_videos.txt' y procesa cada URL de TikTok usando yt-dlp.
    Para cada video, extrae la TOTALIDAD de métricas disponibles, descarga el audio
    en .mp3 mediante FFmpeg, y procesa mediante expresiones regulares (Regex)
    los hashtags para aislarlos limpiamente en su propia propiedad del JSON.
=============================================================================
"""

import os
import json
import time
import random
import re
from datetime import datetime
import yt_dlp
import config

# Configuración de rutas
# Aseguramos la creación de carpetas utilizando las rutas centralizadas
os.makedirs(config.DIR_REGISTROS, exist_ok=True)

# INYECCIÓN DINÁMICA DE FFMPEG AL PATH
if os.path.exists(config.CARPETA_FFMPEG):
    os.environ["PATH"] += os.path.pathsep + config.CARPETA_FFMPEG
else:
    print(f"[ALERTA] No se encontró la carpeta de FFmpeg en: {config.CARPETA_FFMPEG}")


def cargar_maestro():
    if os.path.exists(config.ARCHIVO_MAESTRO):
        with open(config.ARCHIVO_MAESTRO, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def guardar_maestro(datos):
    os.makedirs(config.DIR_REGISTROS, exist_ok=True)
    with open(config.ARCHIVO_MAESTRO, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=4, ensure_ascii=False)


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

    os.makedirs(config.DIR_VIDEOS_SCRAP, exist_ok=True)
    maestro_videos = cargar_maestro()

    # CONTADORES PARA LA ALEATORIEDAD TOTAL DE LOTES DE VIDEOS A PROCESAR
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

        # LÓGICA DE DECISIÓN: ¿Es nuevo o toca actualizar?
        es_nuevo = True
        hacer_actualizacion = False
        ruta_analitica_destino = ""

        if video_id in maestro_videos:
            es_nuevo = False
            fecha_ultima_rev = datetime.strptime(
                maestro_videos[video_id]["fecha_ultima_revision"], "%Y-%m-%d"
            )
            dias_pasados = (ahora - fecha_ultima_rev).days

            if dias_pasados >= config.DIAS_PARA_ACTUALIZAR_METRICAS:
                hacer_actualizacion = True
                ruta_analitica_destino = maestro_videos[video_id]["ruta_analitica"]
                print(
                    f"\n[{index + 1}/{len(enlaces)}] 🔄 ACTUALIZANDO MÉTRICAS: {url} (Pasaron {dias_pasados} días)"
                )
            else:
                faltan = config.DIAS_PARA_ACTUALIZAR_METRICAS - dias_pasados
                print(
                    f"\n[{index + 1}/{len(enlaces)}] ⏭️ [SALTADO] {video_id} - Faltan {faltan} días para su próxima actualización."
                )
                continue
        else:
            print(f"\n[{index + 1}/{len(enlaces)}] 📥 NUEVO VIDEO DETECTADO: {url}")
            carpeta_fecha, carpeta_hora = ahora.strftime("%Y-%m-%d"), ahora.strftime(
                "%H"
            )
            ruta_directorio = os.path.join(
                config.DIR_VIDEOS_SCRAP, carpeta_fecha, carpeta_hora, timestamp_actual
            )
            os.makedirs(ruta_directorio, exist_ok=True)
            ruta_analitica_destino = os.path.join(
                ruta_directorio, "datos_analiticos.json"
            )

        # CONFIGURACIÓN DINÁMICA DE YT-DLP
        opciones_ydl = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
            "ignoreerrors": True,
            "retries": 3,
            "fragment_retries": 3,
            # Le decimos a YT-DLP dónde está FFMPEG Y FFPROBE directamente
            "ffmpeg_location": config.CARPETA_FFMPEG,
            # DEFENSAS ANTIBOT
            "cookiesfrombrowser": ("edge",),
        }

        # Si es nuevo, pedimos que descargue el audio y extraiga el MP3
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
            # Si es actualización, APAGAMOS LA DESCARGA
            opciones_ydl["skip_download"] = True

        try:
            with yt_dlp.YoutubeDL(opciones_ydl) as ydl:
                info_video = ydl.extract_info(url, download=es_nuevo)

                if not info_video:
                    print("  --> ⚠️ [OMITIDO] El video ya no está disponible.")
                    continue

                # Preparar el bloque de métricas actuales
                nuevas_metricas = {
                    "fecha_revision": fecha_hoy_str,
                    "vistas": info_video.get("view_count", 0),
                    "likes": info_video.get("like_count", 0),
                    "comentarios": info_video.get("comment_count", 0),
                    "compartidos": info_video.get("share_count", 0)
                    or info_video.get("repost_count", 0),
                }

                if es_nuevo:
                    # Guardar raw crudo
                    with open(
                        os.path.join(ruta_directorio, "metadata_cruda.json"),
                        "w",
                        encoding="utf-8",
                    ) as f_raw:
                        json.dump(info_video, f_raw, indent=4, ensure_ascii=False)

                    # Extracción de hashtags
                    texto_completo = f"{info_video.get('description', '')} {info_video.get('title', '')}"
                    hashtags_limpios = list(
                        dict.fromkeys(
                            [ht.lower() for ht in re.findall(r"#(\w+)", texto_completo)]
                        )
                    )

                    nuevas_metricas["dias_de_antiguedad"] = 0

                    # Crear estructura JSON base
                    datos_analiticos = {
                        "url_origen": url,
                        "id_video": video_id,
                        "titulo": info_video.get("title", "Sin título"),
                        "descripcion": info_video.get("description", ""),
                        "duracion_segundos": info_video.get("duration"),
                        "autor": {
                            "nickname": info_video.get("uploader"),
                            "nombre_perfil": info_video.get("creator"),
                        },
                        "musica_fondo": {
                            "cancion": info_video.get("track"),
                            "artista": info_video.get("artist"),
                        },
                        "hashtags": hashtags_limpios,
                        "fecha_publicacion_original": info_video.get("upload_date"),
                        "fecha_primer_scraping": ahora.strftime("%Y-%m-%d %H:%M:%S"),
                        "historial_metricas": [nuevas_metricas],  # Lista de historial
                    }

                    # Registrar en el maestro
                    maestro_videos[video_id] = {
                        "ruta_analitica": ruta_analitica_destino,
                        "fecha_primer_scrape": fecha_hoy_str,
                        "fecha_ultima_revision": fecha_hoy_str,
                    }

                elif hacer_actualizacion:
                    # Abrir JSON antiguo y actualizarlo
                    with open(
                        ruta_analitica_destino, "r", encoding="utf-8"
                    ) as f_existente:
                        datos_analiticos = json.load(f_existente)

                    # Calcular días exactos desde que lo vimos la primera vez
                    fecha_primer_str = maestro_videos[video_id]["fecha_primer_scrape"]
                    dias_total = (
                        ahora - datetime.strptime(fecha_primer_str, "%Y-%m-%d")
                    ).days
                    nuevas_metricas["dias_de_antiguedad"] = dias_total

                    # Agregamos la nueva métrica a la cola del historial
                    if "historial_metricas" not in datos_analiticos:
                        datos_analiticos["historial_metricas"] = []
                    datos_analiticos["historial_metricas"].append(nuevas_metricas)

                    # Actualizar fecha en maestro
                    maestro_videos[video_id]["fecha_ultima_revision"] = fecha_hoy_str

                # Guardamos el JSON resultante y el Maestro de inmediato
                with open(ruta_analitica_destino, "w", encoding="utf-8") as f_analitico:
                    json.dump(
                        datos_analiticos, f_analitico, indent=4, ensure_ascii=False
                    )
                guardar_maestro(maestro_videos)

                print("  --> ✅ ¡Datos guardados y Maestro actualizado!")

        except Exception as e:
            print(f"  --> ❌ Error al procesar: {e}")

        # Tiempos de descanso humanizados
        # Estrategia de RATE LIMITING (Lotes dinámicos + Tiempos impredecibles)
        if index < len(enlaces) - 1 and (es_nuevo or hacer_actualizacion):
            contador_peticiones_reales += 1

            # ¿Alcanzamos el tamaño del lote aleatorio definido para este ciclo?
            if contador_peticiones_reales >= lote_aleatorio_objetivo:
                tiempo_descanso = round(
                    random.uniform(config.PAUSA_LOTE_MIN, config.PAUSA_LOTE_MAX), 1
                )
                print(
                    f"\n☕ [PAUSA DE LOTE LARGA] Se completó un lote aleatorio de {contador_peticiones_reales} peticiones reales."
                )
                print(
                    f"   Simulando distracción humana profunda. Volvemos en {tiempo_descanso} segundos..."
                )

                time.sleep(tiempo_descanso)

                # Reiniciamos el contador de este lote y recalculamos el tamaño del SIGUIENTE lote
                contador_peticiones_reales = 0
                lote_aleatorio_objetivo = random.randint(
                    config.LOTE_TAMANO_MIN, config.LOTE_TAMANO_MAX
                )
                print(
                    f"   🎯 Siguiente descanso programado automáticamente después de {lote_aleatorio_objetivo} videos.\n"
                )
            else:
                # Pausa aleatoria normal entre videos individuales
                tiempo_pausa = round(
                    random.uniform(
                        config.PAUSA_CORTESIA_MIN, config.PAUSA_CORTESIA_MAX
                    ),
                    1,
                )
                print(
                    f"  ⏱️ (Esperando {tiempo_pausa}s de cortesía antes del siguiente...)"
                )
                time.sleep(tiempo_pausa)


if __name__ == "__main__":
    procesar_videos()
