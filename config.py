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
from dotenv import load_dotenv

# Cargar las variables del archivo .env al entorno de la computadora
load_dotenv()

# =============================================================================
# 1. RUTAS Y DIRECTORIOS DEL SISTEMA
# =============================================================================
DIRECTORIO_RAIZ_PROYECTO = os.getcwd()

# Ruta de OBSCURA
OBSCURA_PORT = 9222
DIR_OBSCURA = f"http://localhost:{OBSCURA_PORT}"

# Rutas de herramientas externas
CARPETA_FFMPEG = r"D:\JellyFinServer\JellyFinTools"

# Carpetas internas de almacenamiento (se autogeneran si no existen)
DIR_CAPTURAS = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "capturas")
DIR_DIAGNOSTICO = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "diagnostico")
DIR_SESSION = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "session_tiktok")
DIR_VIDEOS_SCRAP = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "videos_tiktok_scrap")

# Archivos de base de datos e índices
ARCHIVO_HTML_DIAG = os.path.join(DIR_DIAGNOSTICO, "contenido_tiktok.html")
ARCHIVO_JSON_DIAG = os.path.join(DIR_DIAGNOSTICO, "datos_rehidratados.json")

# =============================================================================
# 2. PARÁMETROS DE SCRAPING Y RED
# =============================================================================
TAG = "hardwarepc"
URL_OBJETIVO_TAG = f"https://www.tiktok.com/tag/{TAG}"
USER_AGENT_COMUN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# El ID del contenedor de <script> que almacena la base de datos JSON de la página
SELECTOR_CONTAINER_TIKTOK = "__UNIVERSAL_DATA_FOR_REHYDRATION__"

# Palabras clave utilizadas por el sistema de autopsia para detectar bloqueos o captchas
PALABRAS_CONTROL_SEGURIDAD = [
    "verify",
    "captcha",
    "security",
    "login",
    "something went wrong",
]

# ENDPOINTS Y PALABRAS CLAVE DEL TRÁFICO DE RED (05_recolector_nativo.py)====

# Filtros para interceptar solo llamadas de datos de la API de TikTok
KEYWORDS_TRAFICO_API = ["api", "item", "recommend", "challenge", "list"]
PREFIX_ARCHIVOS_CAPTURA = "api_capturada_"
RESOURCE_TYPES_A_BLOQUEAR = ["media", "image"]

# Configuración del Perfil Persistente de Edge
EDGE_LOCALE = "es-ES"
EDGE_ARGS_ADICIONALES = [
    "--disable-blink-features=AutomationControlled",
    "--start-maximized",
]
# LLAVES ESTRUCTURALES DE LA API INTERNA DE TIKTOK================================
# Llaves donde TikTok empaqueta sus listas de videos dentro de las respuestas JSON
LLAVES_LISTAS_TIKTOK = ["itemList", "aweme_list", "items"]

# Identificadores de video y usuario dentro de la estructura de la API
LLAVES_ID_VIDEO = ["id", "aweme_id"]
LLAVES_UNIQUE_ID_USER = ["uniqueId", "unique_id"]

# REGLAS DE AGREGACIÓN============================================================
# Límites del Perro Guardián (Watchdog) del Scroll antes de recargar la página
MAX_SCROLLS_ESTANCADO = 8

# Configuración de descargas de yt-dlp y FFmpeg
NOMBRE_AUDIO_PROCESADO = "audio.mp3"
LIMITE_COMENTARIOS_BD = 30
MAX_COMENTARIOS_YTDLP = [
    LIMITE_COMENTARIOS_BD,  # Número máximo de comentarios totales (sumando comentarios y sus respuestas)
    5,  # Límite de comentarios principales (los que se publican directamente en el video, no las repuestas de otros usuarios)
    0,  # Límite total de comentarios que son respuestas a los comentarios principales
    0,  # Número de respuestas permitidas por comentario principal
]  # Lotes de comentarios por niveles de yt-dlp
# ===============================================================================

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

# ============ AUTO VIDEO LIST CONFIGS =================
# Tiempo de espera antes de que se haga scroll al usar modo scroll automático
SCROLL_PAUSA_MIN = 4.0
SCROLL_PAUSA_MAX = 10.0

# Determina cuánto se despalará en vertical el scroll al usar modo scroll automático
SCROLL_DESPLAZAMIENTO_MIN = 300
SCROLL_DESPLAZAMIENTO_MAX = 950

# Determina cuanto dura la pausa cuando ya no se puede hacer scroll en la página antes de recargar la página
SCROLLING_END_PAUSA_MIN = 15.0
SCROLLING_END_PAUSA_MAX = 35.0

# Tiempo de espera para simular a un humano mirando fijamente la pantalla despues de que cargara el contenido
PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MIN = 6.0
PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MAX = 10.0

# ============ AUTO VIDEO INDIVIDUAL CONFIGS =================
# Simulación de retención humana por video.
# 25% de las veces (Skip Rápido): El video no convenció.            Duración ejemplo -> 1.5 a 3 segundos.
# 55% de las veces (Consumo Normal): Vemos un fragmento promedio.   Duración ejemplo -> 4 a 8.5 segundos.
# 20% de las veces (Alta Retención): El video estuvo interesante.   Duración ejemplo -> 9 a 16 segundos.
RETENCION_BAJA_MIN = 1.5
RETENCION_BAJA_MAX = 3.0

RETENCION_NORMAL_MIN = 4.0
RETENCION_NORMAL_MAX = 8.5

RETENCION_ALTA_MIN = 9.0
RETENCION_ALTA_MAX = 16.0

# Límite de videos individuales vistos antes de recargar la página
PAGE_VIDEO_LIMIT_TO_RELOAD_MIN = 25
PAGE_VIDEO_LIMIT_TO_RELOAD_MAX = 40

# Pausa previa a la recarga (Simulando distracción humana o lectura de comentarios)
PAGE_TIME_TO_RELOAD_MIN = 15.0
PAGE_TIME_TO_RELOAD_MAX = 30.0

# Tiempo de espera para simular a un humano mirando fijamente la pantalla despues de que cargara el contenido
PAGE_ON_RELOAD_VIDEO_INDIVIDUAL_WAIT_TIME_MIN = 2.0
PAGE_ON_RELOAD_VIDEO_INDIVIDUAL_WAIT_TIME_MAX = 5.0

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

# =============================================================================
# 5. CONFIGURACIÓN DE BASE DE DATOS (MULTI-MOTOR)
# =============================================================================

# Modelo de representación vectorial para búsquedas semánticas (Embeddings)
MODELO_EMBEDDINGS = "paraphrase-multilingual-MiniLM-L12-v2"

# Opciones soportadas a futuro: "mariadb", "mysql", "sqlite"
MOTOR_BD = "mariadb"

# Credenciales de conexión para MariaDB / MySQL local
BD_CONFIG = {
    "host": os.getenv(
        "DB_HOST", "localhost"
    ),  # El segundo argumento es un valor por defecto
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_DATABASE"),
    "charset": "utf8mb4",  # Vital para soportar Emojis en los comentarios y hashtags
    "autocommit": True,
}

# Ruta alternativa para cuando se decida usar SQLite en el futuro
RUTA_RAIZ_BD = "data_base"
RUTA_SQLITE_DB = os.path.join(RUTA_RAIZ_BD, "tiktok_maestro.db")

# Fecha por DEFECTO en caso de error al extraer la fecha de un video
FECHA_FALLBACK_SQL = "2000-01-01"

# =============================================================================
# 6. CONFIGURACIÓN DEL CEREBRO GENERATIVO (LLM LOCAL CON OLLAMA)
# =============================================================================

USE_IA = False

MODELO_LLM = "qwen2.5-coder:7b"
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# Parámetros térmicos de los modelos de Ollama
LLM_TEMPERATURE_ESTRICTA = 0.0
LLM_TEMPERATURE_CREATIVA = 0.7

# =============================================================================
# 7. CONFIGURACIÓN DE MEMORIA DE STREAMLIT PARA LA IA
# =============================================================================
DIR_MEMORIA_IA = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "memoria")
ARCHIVO_PERFIL_MEMORIA_IA = os.path.join(DIR_MEMORIA_IA, "perfil_usuario.txt")
