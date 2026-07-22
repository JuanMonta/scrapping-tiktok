"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 01_recolector_tiktok.py
ORDEN DE EJECUCIÓN: Primero (Flujo de Diagnóstico / Emergencia)

DESCRIPCIÓN:
    Conecta de forma segura con una instancia externa del navegador (ej. Docker en puerto 9222).
    Navega al tag objetivo, espera la carga de la red y extrae el código HTML crudo completo,
    guardándolo localmente en 'diagnostico/contenido_tiktok.html'.
    Es ideal para tomar una "fotografía técnica" del estado de la página ante posibles bloqueos.
=============================================================================
"""

from playwright.sync_api import sync_playwright
import time
import os
import config


def iniciar_recoleccion():
    print("Iniciando sistema de extracción analítico...")

    with sync_playwright() as p:
        try:
            print(
                f"Cargando Microsoft Edge con sesión local en: {config.DIR_SESSION}..."
            )
            navegador = p.chromium.launch_persistent_context(
                user_data_dir=config.DIR_SESSION,
                headless=False,
                channel="msedge",
                args=config.EDGE_ARGS_ADICIONALES,
                ignore_default_args=["--enable-automation", "--no-sandbox"],
                viewport=None,
                locale=config.EDGE_LOCALE,
                user_agent=config.USER_AGENT_COMUN,
            )

            pagina = navegador.pages[0] if navegador.pages else navegador.new_page()

            url_objetivo = config.URL_OBJETIVO
            print(f"Navegando a: {url_objetivo}")
            pagina.goto(url_objetivo, timeout=60000)

            print("Esperando a que la red se estabilice...")
            pagina.wait_for_load_state("networkidle", timeout=20000)
            time.sleep(3)

            # VERIFICACIÓN DE REDIRECCIÓN (¿Nos mandó a login?)
            url_final = pagina.url
            print(f"--> URL Actual en Obscura: {url_final}")

            if "login" in url_final:
                print("[ALERTA] TikTok nos redirigió a la página de Login/Bloqueo.")

            # GUARDAR EL HTML (Nuestros nuevos ojos)
            print("Extrayendo el código HTML de la página...")
            html_puro = pagina.content()

            # Asegurar que la carpeta exista antes de intentar guardar
            os.makedirs(config.DIR_DIAGNOSTICO, exist_ok=True)

            # Guardamos el HTML en un archivo local (Estilo manejo de archivos en Java)
            with open(config.ARCHIVO_HTML_DIAG, "w", encoding="utf-8") as archivo:
                archivo.write(html_puro)
            print(f"--> ¡Código HTML guardado en '{config.ARCHIVO_HTML_DIAG}'!")

            # INTENTO DE EXTRACCIÓN GENÉRICA
            print("Buscando enlaces de videos...")
            enlaces = pagina.query_selector_all("a")
            enlaces_video = [
                e.get_attribute("href")
                for e in enlaces
                if e.get_attribute("href") and "/video/" in e.get_attribute("href")
            ]

            print(f"\nSe encontraron {len(enlaces_video)} enlaces de videos de TikTok.")

            if enlaces_video:
                print("-" * 50)
                for index, url in enumerate(enlaces_video[:5]):
                    print(f"Video #{index + 1}: {url}")
                print("-" * 50)
            else:
                print("[Aviso] No se encontraron URLs de videos en este lote.")

        except Exception as e:
            print(f"\n[ERROR] Ocurrió un problema: {e}")
        finally:
            if "navegador" in locals():
                print("Cerrando conexión de forma segura...")
                navegador.close()


if __name__ == "__main__":
    iniciar_recoleccion()
