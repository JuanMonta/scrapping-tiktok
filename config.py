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
import time
from enum import Enum

from dotenv import load_dotenv

# Cargar las variables del archivo .env al entorno de la computadora
load_dotenv()

# =============================================================================
# 1. RUTAS Y DIRECTORIOS DEL SISTEMA
# =============================================================================
DIRECTORIO_RAIZ_PROYECTO = os.getcwd()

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
class ScrappingMode(Enum):
    TAG = "tag"
    SEARCH = "search"  # Las búsquedas requieren iniciar sesión


# El navegador inicia en la sección de tag o de búsquedas
SCRAPPING_MODE = ScrappingMode.TAG
TAG = "hardwarepc"
SEARCH = "cosmos"


def fuente_descubrimiento():
    """Fuente de descubrimiento de los videos de la sesión actual.

    Valores normalizados y auto-descriptivos:
      - 'tag:<tag>'    -> feed de un hashtag (modo lista con SCRAPPING_MODE=TAG)
      - 'search:<q>'   -> búsqueda (modo lista con SCRAPPING_MODE=SEARCH)
      - 'fyp'          -> feed 'Para Ti' / aleatorio (modo individual o manual)

    Importante: los modos que cargan la portada principal de TikTok (individual
    y manual) muestran videos ALEATORIOS, no del tag configurado. Por eso su
    fuente es 'fyp', no 'tag:...'. Esto mantiene honesta la metadata analítica.
    """
    if (
        SCRAPPING_MODE == ScrappingMode.TAG
        and SCROLL_MODE == ScrollMode.AUTO_VIDEO_LIST
    ):
        return f"tag:{TAG}"
    if (
        SCRAPPING_MODE == ScrappingMode.SEARCH
        and SCROLL_MODE == ScrollMode.AUTO_VIDEO_LIST
    ):
        return f"search:{SEARCH}"
    return "fyp"


# NO tocar: Cuando el modo de scrapping es 'search' el navegador necesita una firma de tiempo rea actualizada
TIMESTAMP_ACTUAL = int(time.time() * 1000)

URL_PRINCIPAL_TIKTOK = "https://www.tiktok.com"

URL_OBJETIVO = (
    f"{URL_PRINCIPAL_TIKTOK}/tag/{TAG}"
    if SCRAPPING_MODE == ScrappingMode.TAG
    else f"{URL_PRINCIPAL_TIKTOK}/search/video?q={SEARCH}&t={TIMESTAMP_ACTUAL}"
)


# Opciones permitidas de scroll
class ScrollMode(Enum):
    MANUAL = "manual"
    AUTO_VIDEO_LIST = "auto_video_list"
    AUTO_VIDEO_INDIVIDUAL = "auto_video_individual"


# Modo de scroll
SCROLL_MODE = ScrollMode.AUTO_VIDEO_LIST

# ============ AUTO VIDEO LIST CONFIGS =============================
# Tiempo de espera antes de que se haga scroll al usar modo scroll automático
SCROLL_PAUSA_MIN = 4.0  # Número Decimal
SCROLL_PAUSA_MAX = 10.0  # Número Decimal

# Determina cuánto se despalará en vertical el scroll al usar modo scroll automático
SCROLL_DESPLAZAMIENTO_MIN = 300  # Número Entero
SCROLL_DESPLAZAMIENTO_MAX = 950  # Número Entero

# Determina cuanto dura la pausa cuando ya no se puede hacer scroll en la página antes de recargar la página
SCROLLING_END_PAUSA_MIN = 15.0  # Número Decimal
SCROLLING_END_PAUSA_MAX = 35.0  # Número Decimal

# Tiempo de espera para simular a un humano mirando fijamente la pantalla despues de que cargara el contenido
PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MIN = 6.0  # Número Decimal
PAGE_ON_RELOAD_VIDEO_LIST_WAIT_TIME_MAX = 10.0  # Número Decimal

# Cantidad de videos acumulados en pantalla antes de forzar una recarga
DOM_LIMIT_SEARCH_MIN = 100  # Número Entero
DOM_LIMIT_SEARCH_MAX = 140  # Número Entero

# ============ AUTO VIDEO INDIVIDUAL CONFIGS ============================
# Simulación de retención humana por video.
# 25% de las veces (Skip Rápido): El video no convenció.            Duración ejemplo -> 1.5 a 3 segundos.
# 55% de las veces (Consumo Normal): Vemos un fragmento promedio.   Duración ejemplo -> 4 a 8.5 segundos.
# 20% de las veces (Alta Retención): El video estuvo interesante.   Duración ejemplo -> 9 a 16 segundos.
RETENCION_BAJA_MIN = 1.5  # Número Decimal
RETENCION_BAJA_MAX = 3.0  # Número Decimal

RETENCION_NORMAL_MIN = 4.0  # Número Decimal
RETENCION_NORMAL_MAX = 8.5  # Número Decimal

RETENCION_ALTA_MIN = 9.0  # Número Decimal
RETENCION_ALTA_MAX = 16.0  # Número Decimal

# Límite de videos individuales vistos antes de recargar la página
PAGE_VIDEO_LIMIT_TO_RELOAD_MIN = 25  # Número Entero
PAGE_VIDEO_LIMIT_TO_RELOAD_MAX = 40  # Número Entero

# Pausa previa a la recarga (Simulando distracción humana o lectura de comentarios)
PAGE_TIME_TO_RELOAD_MIN = 15.0  # Número Decimal
PAGE_TIME_TO_RELOAD_MAX = 30.0  # Número Decimal

# Tiempo de espera para simular a un humano mirando fijamente la pantalla despues de que cargara el contenido
PAGE_ON_RELOAD_VIDEO_INDIVIDUAL_WAIT_TIME_MIN = 2.0  # Número Decimal
PAGE_ON_RELOAD_VIDEO_INDIVIDUAL_WAIT_TIME_MAX = 5.0  # Número Decimal

# Límites de memoria caché para  el Navegador (en bytes)
CACHE_DISCO_MAX_BYTES = "104857600"  # 100 MB   # Número Entero
CACHE_MEDIA_MAX_BYTES = "52428800"  # 50 MB     # Número Entero

# ENDPOINTS Y PALABRAS CLAVE DEL TRÁFICO DE RED (05_recolector_nativo.py)===================================

USER_AGENT_COMUN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# El ID del contenedor de <script> que almacena la base de datos JSON de la página
SELECTOR_CONTAINER_TIKTOK = "__UNIVERSAL_DATA_FOR_REHYDRATION__"

# =============================================================================
# PALABRAS CLAVE DE CONTROL PARA
# Detectan si TikTok cambió sus sistemas de seguridad o bloqueó la sesión.
# Agrupadas por categoría de riesgo para el semáforo final.
# =============================================================================
CONTROL_SEGURIDAD_POR_CATEGORIA = {
    # Sistemas de seguridad de Bytedance
    "Antibot / Verificacion": [
        "verify",
        "slardar",
        "bm_verify",
        "msToken",
        "ttwid",
        "odin_token",
        "x-bogus",
        "secsdk",
        "secu_reason",
        "risk_control",
    ],
    "Captcha / Riesgo": [
        "captcha",
        "challenge",
        "risk",
        "_ab",
        "abnormal",
        "grecaptcha",
    ],
    "Bloqueo / Login": [
        "login",
        "block",
        "blocked",
        "denied",
        "forbidden",
        "access denied",
        "unavailable",
        "403",
        "unusual traffic",
    ],
    "Error / Limite": [
        "something went wrong",
        "oops",
        "error",
        "too many requests",
        "rate limit",
        "refresh",
        "try again",
        "network error",
    ],
}

# Lista plana de todas las palabras (mantiene compatibilidad con otros scripts)
PALABRAS_CONTROL_SEGURIDAD = [
    palabra for grupo in CONTROL_SEGURIDAD_POR_CATEGORIA.values() for palabra in grupo
]

# Palabras CRÍTICAS de alto valor: solo aparecen cuando hay un bloqueo o error real.
# NO confundir con las anteriores (nombres de SDK), que son normales en una pagina sana.
PALABRAS_CONTROL_CRITICAS = [
    "something went wrong",
    "unusual traffic",
    "access denied",
    "rate limit",
    "too many requests",
    "forbidden",
    "unavailable in your region",
    "verification required",
    "prove you're human",
    "you've been blocked",
    "detected unusual traffic",
    "please wait while we verify",
]

# Contenedores de datos JSON que TikTok inyecta dentro de <script> (rehidratación)
CONTENEDORES_DATOS_SCRIPT = [
    "__UNIVERSAL_DATA_FOR_REHYDRATION__",
    "__NEXT_DATA__",
    "__INITIAL_STATE__",
    "SIGI_STATE",
]

# Filtros para interceptar solo llamadas de datos de la API de TikTok
KEYWORDS_TRAFICO_API = [
    "api",
    "item",
    "recommend",
    "challenge",
    "list",
    "search",
    "explore",
    "general",
]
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
LLAVES_LISTAS_TIKTOK = ["itemList", "aweme_list", "items", "data"]

# Identificadores de video y usuario dentro de la estructura de la API
LLAVES_ID_VIDEO = ["id", "aweme_id"]
LLAVES_UNIQUE_ID_USER = ["uniqueId", "unique_id"]

# REGLAS DE AGREGACIÓN============================================================
# Límites del Perro Guardián (Watchdog) del Scroll antes de recargar la página
MAX_SCROLLS_ESTANCADO = 8  # Número Entero

# Configuración de descargas de yt-dlp y FFmpeg
NOMBRE_AUDIO_PROCESADO = "audio.mp3"
LIMITE_COMENTARIOS_BD = 30  # Número Entero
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

# =============================================================================
# 3. REGLAS DE NEGOCIO Y EVASIÓN ANTIBOT (RATE LIMITING)
# =============================================================================
# Regla para actualización de métricas longitudinales
DIAS_PARA_ACTUALIZAR_METRICAS = 7  # Número Entero

# Rangos aleatorios de tiempo de espera entre videos individuales (en segundos)
PAUSA_CORTESIA_MIN = 3.0  # Número Decimal
PAUSA_CORTESIA_MAX = 15.0  # Número Decimal

# Configuración de lotes dinámicos para descansos largos
LOTE_TAMANO_MIN = 7
LOTE_TAMANO_MAX = 13

# Rangos aleatorios para descansos largos al completar un lote (en segundos)
PAUSA_LOTE_MIN = 60.0  # Número Decimal
PAUSA_LOTE_MAX = 180.0  # Número Decimal

# =============================================================================
# 4. CONFIGURACIÓN DE INTELIGENCIA ARTIFICIAL (WHISPER)
# =============================================================================
MODELO_WHISPER = "base"
IDIOMA_WHISPER = "es"
LONGITUD_MIN_PARRAFO = (
    120  # Caracteres mínimos antes de cortar párrafo en punto   # Número Entero
)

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
    "port": int(os.getenv("DB_PORT", "3306")),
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
LLM_TEMPERATURE_ESTRICTA = 0.0  # Número Decimal
LLM_TEMPERATURE_CREATIVA = 0.7  # Número Decimal

# =============================================================================
# 7. CONFIGURACIÓN DE MEMORIA DE STREAMLIT PARA LA IA
# =============================================================================
DIR_MEMORIA_IA = os.path.join(DIRECTORIO_RAIZ_PROYECTO, "memoria")
ARCHIVO_PERFIL_MEMORIA_IA = os.path.join(DIR_MEMORIA_IA, "perfil_usuario.txt")

# =============================================================================
# 8. OVERLAY VISUAL PARA EL OPERADOR (Shadow DOM, NO afecta la red)
#    Puro feedback visual en el navegador: no sale a la red, no altera el
#    fingerprint de detección antibot de TikTok.
# =============================================================================

# Si False, desactiva por completo el overlay (el scraping no cambia nada)
OVERLAY_ACTIVO = True

# Duración por defecto (segundos) de los toasts de notificación
OVERLAY_DURACION_TOAST = 7  # Número Entero
