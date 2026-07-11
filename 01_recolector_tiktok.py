"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 03_recolector_tiktok.py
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


def iniciar_recoleccion():
    print("Iniciando sistema de extracción analítico...")

    with sync_playwright() as p:
        try:
            print("Conectando a Obscura en Docker (puerto 9222)...")
            navegador = p.chromium.connect_over_cdp("http://localhost:9222")

            user_agent_comun = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

            if len(navegador.contexts) > 0:
                contexto = navegador.contexts[0]
            else:
                contexto = navegador.new_context(user_agent=user_agent_comun)

            if len(contexto.pages) > 0:
                pagina = contexto.pages[0]
            else:
                pagina = contexto.new_page()

            url_objetivo = "https://www.tiktok.com/tag/hardwarepc"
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
            os.makedirs("diagnostico", exist_ok=True)

            # Guardamos el HTML en un archivo local (Estilo manejo de archivos en Java)
            with open(
                "diagnostico/contenido_tiktok.html", "w", encoding="utf-8"
            ) as archivo:
                archivo.write(html_puro)
            print("--> ¡Código HTML guardado en 'diagnostico/contenido_tiktok.html'!")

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
