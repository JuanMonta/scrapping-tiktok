"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 01_recolector_tiktok.py
ORDEN DE EJECUCIÓN: Primero (Flujo de Diagnóstico / Emergencia)

DESCRIPCIÓN:
    Navega al tag objetivo, espera la carga de la red y extrae el código HTML
    crudo completo, guardándolo localmente en 'diagnostico/contenido_tiktok.html'.
    Es ideal para tomar una "fotografía técnica" del estado de la página ante
    posibles bloqueos.

ESTÁNDARES APLICADOS:
    - Logging en lugar de print() para auditoría y depuración.
    - Jerarquía de errores propia (RecolectorError y subclases).
    - Reintentos con backoff exponencial para fallos transitorios de red.
    - Type hints y docstrings en todas las funciones.
    - Patrón de clase de servicio única, configurable por el constructor.
=============================================================================
"""

import logging
import os
import time
from typing import Final

from playwright.sync_api import BrowserContext, Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

import config

# =============================================================================
# 1. CONFIGURACIÓN DE LOGGING
# =============================================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger: Final[logging.Logger] = logging.getLogger(__name__)


# =============================================================================
# 2. CONSTANTES DE CONTROL
# =============================================================================
TIMEOUT_NAVEGACION_MS: Final[int] = 60000
TIMEOUT_NETWORK_IDLE_MS: Final[int] = 20000
SEGUNDOS_ESPERA_EXTRA: Final[float] = 3.0
MAX_REINTENTOS_NAVEGACION: Final[int] = 3
MAX_REINTENTOS_EXTRACCION: Final[int] = 3
VISTA_PREVIA_URLS: Final[int] = 5


# =============================================================================
# 3. JERARQUÍA DE ERRORES
# =============================================================================
class RecolectorError(Exception):
    """Error base de todo el flujo de recolección de TikTok."""


class NavegacionError(RecolectorError):
    """Error al lanzar el navegador o navegar a la URL objetivo."""


class ExtraccionError(RecolectorError):
    """Error al extraer el HTML o los enlaces de videos de la página."""


class PersistenciaError(RecolectorError):
    """Error al guardar el HTML de diagnóstico en disco."""


# =============================================================================
# 4. FUNCIONES AUXILIARES
# =============================================================================
def _reintentar(
    descripcion: str,
    operacion: callable,
    reintentos: int = MAX_REINTENTOS_NAVEGACION,
) -> any:
    """Ejecuta ``operacion`` con reintentos y backoff exponencial.

    Args:
        descripcion: Texto usado en los mensajes de log para identificar la etapa.
        operacion: Callable sin argumentos que representa el paso a reintentar.
        reintentos: Número máximo de intentos antes de propagar el error.

    Returns:
        El resultado de ``operacion`` si algún intento tiene éxito.

    Raises:
        NavegacionError: Si todos los intentos fallan por error de Playwright.
    """
    for intento in range(1, reintentos + 1):
        try:
            logger.info(f"Ejecutando: {descripcion} (intento {intento}/{reintentos})")
            return operacion()
        except (PlaywrightError, PlaywrightTimeoutError) as e:
            if intento == reintentos:
                logger.error(f"'{descripcion}' falló tras {reintentos} intentos: {e}")
                raise NavegacionError(f"{descripcion}: {e}") from e
            retroceso = 2 ** (intento - 1)
            logger.warning(
                f"Intento {intento} de '{descripcion}' falló: {e}. "
                f"Reintentando en {retroceso}s..."
            )
            time.sleep(retroceso)
    raise NavegacionError(f"{descripcion}: sin resultados tras {reintentos} intentos")


def _extraer_enlaces_video(pagina: Page) -> list[str]:
    """Extrae los hrefs de los videos del tag desde el DOM actual.

    Args:
        pagina: Página de Playwright ya cargada.

    Returns:
        Lista de URLs de videos de TikTok encontradas.

    Raises:
        ExtraccionError: Si no se puede interrogar el DOM.
    """
    try:
        enlaces = pagina.query_selector_all("a")
        enlaces_video = [
            enlace.get_attribute("href")
            for enlace in enlaces
            if (href := enlace.get_attribute("href")) and "/video/" in href
        ]
        return list(
            dict.fromkeys(enlaces_video)
        )  # Elimina duplicados preservando orden
    except PlaywrightError as e:
        logger.error(f"No se pudieron extraer los enlaces de video: {e}")
        raise ExtraccionError(f"Extracción de enlaces fallida: {e}") from e


def _guardar_html(html_puro: str) -> str:
    """Persiste el HTML crudo en el archivo de diagnóstico.

    Args:
        html_puro: Contenido HTML completo de la página.

    Returns:
        Ruta absoluta del archivo guardado.

    Raises:
        PersistenciaError: Si la carpeta o el archivo no se pueden crear/escribir.
    """
    try:
        os.makedirs(config.DIR_DIAGNOSTICO, exist_ok=True)
        with open(config.ARCHIVO_HTML_DIAG, "w", encoding="utf-8") as archivo:
            archivo.write(html_puro)
        logger.info(f"Código HTML guardado en '{config.ARCHIVO_HTML_DIAG}'.")
        return config.ARCHIVO_HTML_DIAG
    except OSError as e:
        logger.error(f"No se pudo guardar el HTML en '{config.ARCHIVO_HTML_DIAG}': {e}")
        raise PersistenciaError(
            f"No se pudo guardar el HTML: {config.ARCHIVO_HTML_DIAG} -> {e}"
        ) from e


# =============================================================================
# 5. CLASE DE SERVICIO PRINCIPAL
# =============================================================================
class RecolectorTikTok:
    """Servicio encargado de tomar una fotografía técnica del tag objetivo."""

    def __init__(
        self,
        url_objetivo: str | None = None,
        dir_sesion: str | None = None,
    ) -> None:
        """Inicializa el recolector con la configuración del proyecto.

        Args:
            url_objetivo: URL a la que navegar. Por defecto usa config.URL_OBJETIVO.
            dir_sesion: Perfil persistente de Edge. Por defecto usa config.DIR_SESSION.
        """
        self.url_objetivo: str = url_objetivo or config.URL_OBJETIVO
        self.dir_sesion: str = dir_sesion or config.DIR_SESSION

    def _crear_contexto(self, p: any) -> BrowserContext:
        """Lanza Edge con el perfil persistente de sesión local.

        Args:
            p: Instancia de Playwright (sync_playwright ya iniciada).

        Returns:
            BrowserContext persistente con la sesión de TikTok.

        Raises:
            NavegacionError: Si el navegador no puede iniciar.
        """
        try:
            logger.info(
                f"Cargando Microsoft Edge con sesión local en: {self.dir_sesion}"
            )
            return p.chromium.launch_persistent_context(
                user_data_dir=self.dir_sesion,
                headless=False,
                channel="msedge",
                args=config.EDGE_ARGS_ADICIONALES,
                ignore_default_args=["--enable-automation", "--no-sandbox"],
                viewport=None,
                locale=config.EDGE_LOCALE,
                user_agent=config.USER_AGENT_COMUN,
            )
        except PlaywrightError as e:
            logger.error(
                f"No se pudo lanzar el navegador con perfil '{self.dir_sesion}': {e}"
            )
            raise NavegacionError(f"Lanzamiento del navegador fallido: {e}") from e

    def _obtener_pagina(self, contexto: BrowserContext) -> Page:
        """Recupera o crea la página principal del contexto.

        Args:
            contexto: Contexto persistente recién lanzado.

        Returns:
            Página principal lista para navegar.
        """
        return contexto.pages[0] if contexto.pages else contexto.new_page()

    def _navegar_y_esperar(self, pagina: Page) -> str:
        """Navega a la URL objetivo y espera a que la red se estabilice.

        Args:
            pagina: Página de Playwright sobre la que navegar.

        Returns:
            URL final tras la carga (para detectar redirecciones a login).

        Raises:
            NavegacionError: Si la navegación falla tras los reintentos.
        """
        _reintentar(
            descripcion=f"Navegación a {self.url_objetivo}",
            operacion=lambda: pagina.goto(
                self.url_objetivo, timeout=TIMEOUT_NAVEGACION_MS
            ),
        )
        _reintentar(
            descripcion="Espera de red estable (networkidle)",
            operacion=lambda: pagina.wait_for_load_state(
                "networkidle", timeout=TIMEOUT_NETWORK_IDLE_MS
            ),
        )
        time.sleep(SEGUNDOS_ESPERA_EXTRA)
        return pagina.url

    def _verificar_redireccion(self, url_final: str) -> None:
        """Alerta en el log si TikTok redirigió a una página de login/bloqueo.

        Args:
            url_final: URL donde quedó la página tras la carga.
        """
        if "login" in url_final:
            logger.warning("[ALERTA] TikTok redirigió a la página de Login/Bloqueo.")

    def ejecutar(self) -> dict:
        """Ejecuta el flujo completo de recolección y diagnóstico.

        Returns:
            Diccionario con los resultados del diagnóstico:
            {
                "url_final": str,
                "archivo_html": str,
                "total_enlaces_video": int,
                "enlaces_muestra": list[str],
            }

        Raises:
            RecolectorError: Ante cualquier fallo no recuperable del flujo.
        """
        logger.info("Iniciando sistema de extracción analítico...")
        contexto: BrowserContext | None = None

        try:
            with sync_playwright() as p:
                contexto = self._crear_contexto(p)
                pagina = self._obtener_pagina(contexto)

                url_final = self._navegar_y_esperar(pagina)
                logger.info(f"--> URL actual en la página: {url_final}")
                self._verificar_redireccion(url_final)

                logger.info("Extrayendo el código HTML de la página...")
                html_puro = _reintentar(
                    descripcion="Extracción del HTML de la página",
                    operacion=pagina.content,
                    reintentos=MAX_REINTENTOS_EXTRACCION,
                )
                archivo_html = _guardar_html(html_puro)

                logger.info("Buscando enlaces de videos...")
                enlaces_video = _extraer_enlaces_video(pagina)
                logger.info(
                    f"Se encontraron {len(enlaces_video)} enlaces de videos de TikTok."
                )

                muestra = enlaces_video[:VISTA_PREVIA_URLS]
                if muestra:
                    for index, url in enumerate(muestra, start=1):
                        logger.info(f"Video #{index}: {url}")
                else:
                    logger.warning(
                        "[Aviso] No se encontraron URLs de videos en este lote."
                    )

                return {
                    "url_final": url_final,
                    "archivo_html": archivo_html,
                    "total_enlaces_video": len(enlaces_video),
                    "enlaces_muestra": muestra,
                }
        finally:
            if contexto is not None:
                logger.info("Cerrando conexión de forma segura...")
                try:
                    contexto.close()
                except PlaywrightError as e:
                    logger.warning(f"El cierre del navegador reportó un problema: {e}")


# =============================================================================
# 6. EJEMPLO DE USO
# =============================================================================
if __name__ == "__main__":
    recolector = RecolectorTikTok()
    try:
        resultado = recolector.ejecutar()
        logger.info(
            "Diagnóstico completado: %s enlaces, HTML en %s",
            resultado["total_enlaces_video"],
            resultado["archivo_html"],
        )
    except KeyboardInterrupt:
        logger.info(
            "Ejecución interrumpida por el usuario (Ctrl+C). "
            "El navegador se cerró correctamente (bloque finally)."
        )
        raise SystemExit(130) from None
    except RecolectorError as e:
        logger.error(f"El flujo de diagnóstico falló: {e}")
        raise SystemExit(1) from e
    except Exception as e:  # Cualquier fallo imprevisto no tipificado
        logger.critical(f"Fallo imprevisto no controlado: {e}")
        raise SystemExit(2) from e
