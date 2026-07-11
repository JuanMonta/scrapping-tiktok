"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: config.py
DESCRIPCIÓN:
    Módulo central de configuración empresarial. Contiene todas las rutas,
    parámetros de red, límites de almacenamiento y reglas de evasión antibot.
=============================================================================
"""

import os
from enum import Enum

# =============================================================================
# 1. RUTAS Y DIRECTORIOS DEL SISTEMA
# =============================================================================
DIRECTORIO_RAIZ_PROYECTO = os.getcwd()

# Rutas de herramientas externas
CARPETA_FFMPEG = r"D:\JellyFinServer\JellyFinTools"

# Carpetas internas de almacenamiento (se autogeneran si no existen)
DIR_SESSION = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "session_tiktok")
DIR_CAPTURAS = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "capturas")
DIR_DIAGNOSTICO = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "diagnostico")
DIR_REGISTROS = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "registros")
DIR_VIDEOS_SCRAP = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "videos_tiktok_scrap")

# Archivos de base de datos e índices
ARCHIVO_ENLACES = os.path.join(DIR_REGISTROS, "enlaces_videos.txt")
ARCHIVO_MAESTRO = os.path.join(DIR_REGISTROS, "registro_maestro_videos.json")
ARCHIVO_HTML_DIAG = os.path.join(DIR_DIAGNOSTICO, "contenido_tiktok.html")
ARCHIVO_JSON_DIAG = os.path.join(DIR_DIAGNOSTICO, "datos_rehidratados.json")

# =============================================================================
# 2. PARÁMETROS DE SCRAPING Y RED
# =============================================================================
URL_OBJETIVO_TAG = "https://www.tiktok.com/tag/hardwarepc"
USER_AGENT_COMUN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# Impedir que cargue los videos e imágenes cuando se hace scroll autmático.
# El scroll autmático su función principal es obtener la url de los vidos, no descargarlos para verlos.
BLOCK_MULTIMEDIA = True


# Opciones permitidas de scroll
class ScrollMode(Enum):
    MANUAL = "manual"
    AUTO_VIDEO_LIST = "auto_video_list"
    AUTO_VIDEO_INDIVIDUAL = "auto_video_individual"


# Modo de scroll
SCROLL_MODE = ScrollMode.AUTO_VIDEO_LIST

# Límites de memoria caché para  el Navegador (en bytes)
CACHE_DISCO_MAX_BYTES = "104857600"  # 100 MB
CACHE_MEDIA_MAX_BYTES = "52428800"  # 50 MB

# =============================================================================
# 3. REGLAS DE NEGOCIO Y EVASIÓN ANTIBOT (RATE LIMITING)
# =============================================================================
# Regla para actualización de métricas longitudinales
DIAS_PARA_ACTUALIZAR_METRICAS = 7

# Rangos aleatorios de tiempo de espera entre videos individuales (en segundos)
PAUSA_CORTESIA_MIN = 3.0
PAUSA_CORTESIA_MAX = 15.0

# Configuración de lotes dinámicos para descansos largos
LOTE_TAMANO_MIN = 7
LOTE_TAMANO_MAX = 13

# Rangos aleatorios para descansos largos al completar un lote (en segundos)
PAUSA_LOTE_MIN = 60.0
PAUSA_LOTE_MAX = 180.0

# =============================================================================
# 4. CONFIGURACIÓN DE INTELIGENCIA ARTIFICIAL (WHISPER)
# =============================================================================
MODELO_WHISPER = "base"
IDIOMA_WHISPER = "es"
LONGITUD_MIN_PARRAFO = 120  # Caracteres mínimos antes de cortar párrafo en punto
