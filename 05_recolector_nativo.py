"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: 01_recolector_nativo.py
ORDEN DE EJECUCIÓN: Primero (Flujo de Producción)

DESCRIPCIÓN:
    Inicia Microsoft Edge utilizando un perfil persistente ('session_tiktok')
    para simular un comportamiento humano y mantener sesiones activas.
    Actúa como un "Radar de Red" interceptando en tiempo real el tráfico de TikTok.
    Cuando detecta llamadas de API que contienen datos estructurados de videos,
    los guarda automáticamente dentro de la carpeta 'capturas/'.
=============================================================================
"""

import os
from playwright.sync_api import sync_playwright
import json
import time
import config

# Configuración de rutas
# Aseguramos la creación de carpetas utilizando las rutas centralizadas
os.makedirs(config.DIR_CAPTURAS, exist_ok=True)
os.makedirs(config.DIR_SESSION, exist_ok=True)


# CONJUNTO GLOBAL PARA EVITAR DUPLICADOS EN LA SESIÓN ACTUAL
VIDEOS_CAPTURA_MEMORIA = set()


def extraer_ids_de_lote(nodo):
    # Busca de forma recursiva todos los IDs de videos dentro del JSON interceptado.
    ids = set()
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if k in ["itemList", "aweme_list", "items"] and isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        video_id = item.get("id") or item.get("aweme_id")
                        if video_id:
                            ids.add(str(video_id))
            else:
                ids.update(extraer_ids_de_lote(v))
    elif isinstance(nodo, list):
        for elemento in nodo:
            ids.update(extraer_ids_de_lote(elemento))
    return ids


def analizar_trafico_red(response):
    try:
        url = response.url
        if "tiktok.com" in url:
            # Filtro de endpoints de datos
            if any(
                keyword in url
                for keyword in ["api", "item", "recommend", "challenge", "list"]
            ):
                try:
                    datos = response.json()

                    # 🆕 Extraemos los IDs de este paquete específico
                    ids_en_respuesta = extraer_ids_de_lote(datos)

                    if ids_en_respuesta:
                        # Calculamos la diferencia: ¿Qué IDs de aquí NO hemos visto antes?
                        nuevos_ids = ids_en_respuesta - VIDEOS_CAPTURA_MEMORIA

                        if nuevos_ids:
                            # ¡Botín nuevo detectado! Actualizamos el registro global
                            VIDEOS_CAPTURA_MEMORIA.update(nuevos_ids)

                            # Procedemos a guardar el archivo JSON
                            nombre_archivo = (
                                f"api_capturada_{int(time.time() * 1000)}.json"
                            )
                            ruta_completa = os.path.join(
                                config.DIR_CAPTURAS, nombre_archivo
                            )

                            with open(ruta_completa, "w", encoding="utf-8") as f:
                                json.dump(datos, f, indent=4, ensure_ascii=False)

                            print(
                                f"🌟 [¡NUEVO LOTE!] Guardado en: capturas/{nombre_archivo} (Aporta {len(nuevos_ids)} videos nuevos)"
                            )
                        else:
                            # Si todos los IDs ya existían, el scroll repitió datos. Lo ignoramos en silencio.
                            pass

                except Exception:
                    pass
    except Exception:
        pass


def iniciar_recoleccion_persistente():
    print("Iniciando navegador con Perfil Persistente... 🥷")

    with sync_playwright() as p:
        try:
            print(
                f"Cargando Microsoft Edge con datos guardados en: {config.DIR_SESSION}"
            )

            contexto = p.chromium.launch_persistent_context(
                user_data_dir=config.DIR_SESSION,
                headless=False,
                channel="msedge",
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--start-maximized",
                    # LÍMITES DE ALMACENAMIENTO:
                    "--disk-cache-size=104857600",  # Limita la caché general a máximo 100 MB
                    "--media-cache-size=52428800",  # Limita la caché de videos/audio a máximo 50 MB
                ],
                ignore_default_args=["--enable-automation", "--no-sandbox"],
                viewport=None,
                locale="es-ES",
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                service_workers="block",
            )

            contexto.add_init_script("delete Navigator.prototype.webdriver;")
            contexto.on("response", analizar_trafico_red)

            pagina = contexto.pages[0] if contexto.pages else contexto.new_page()

            # =================================================================
            # -----------------------------------------------------------------
            # 🛑 EL ESCUDO TÉRMICO: Bloquear imágenes y videos para no usar CPU
            # -----------------------------------------------------------------

            if config.BLOCK_MULTIMEDIA:

                def bloquear_multimedia(route):
                    # Ignoramos todo lo que sea un video, audio o imagen
                    if route.request.resource_type in ["media", "image"]:
                        route.abort()
                    else:
                        route.continue_()

                # Activamos el escudo en la página actual
                pagina.route("**/*", bloquear_multimedia)
            # ===================================================================

            url_objetivo = config.URL_OBJETIVO_TAG
            print(f"Navegando a: {url_objetivo}...")
            pagina.goto(url_objetivo, timeout=60000)

            print("\n" + "=" * 60)
            print(" ¡RADAR DE RED ACTIVO EN TIEMPO REAL!")
            print(
                f" Los archivos ahora se guardan ordenadamente en la carpeta '{config.DIR_CAPTURAS}'."
            )
            print(" Presiona CTRL + C aquí en la terminal para detener el proceso.")
            print("=" * 60 + "\n")

            if config.SCROLL_MODE == config.ScrollMode.MANUAL:
                # Mantener para usar scroll manual en la ventana de edge
                while True:
                    pagina.wait_for_timeout(500)

            elif config.SCROLL_MODE == config.ScrollMode.AUTO_VIDEO_LIST:
                # --- LOOP DE SCROLL AUTOMÁTICO EN LISTAS ---
                print("[AUTO] Iniciando scroll automático en segundo plano...")
                while True:
                    # Desplaza la página 800 píxeles hacia abajo sin usar tu mouse real
                    pagina.evaluate("window.scrollBy(0, 800);")

                    # Esperamos 5 segundos para dar tiempo a que carguen los nuevos videos y la API responda
                    pagina.wait_for_timeout(5000)

            elif config.SCROLL_MODE == config.ScrollMode.AUTO_VIDEO_INDIVIDUAL:
                # --- LOOP DE SCROLL AUTOMÁTICO PARA VIDEOS INDIVIDUALES ---
                print("[AUTO] Iniciando salto de videos de uno en uno...")
                while True:
                    # Simula presionar la tecla "Flecha Abajo" directamente en el navegador
                    pagina.keyboard.press("ArrowDown")

                    # Le damos 5 segundos a cada video para simular comportamiento humano
                    # y permitir que la API cargue el siguiente lote en la red
                    pagina.wait_for_timeout(5000)

        except KeyboardInterrupt:
            print("\nDeteniendo el radar de forma segura por el usuario...")
            print(
                "Apagando el motor sin esperar a Playwright para evitar bloqueos de CPU..."
            )
            # Usamos os._exit(0) para matar el proceso de Python instantáneamente.
            # Esto evita el bucle infinito y mantiene tu procesador a 48 grados.
            os._exit(0)
        except Exception as e:
            print(f"\n[ERROR] Ocurrió un fallo general: {e}")
        finally:
            if "contexto" in locals():
                print("Limpiando procesos y cerrando navegador...")
                try:
                    # Le damos 2 segundos al sistema para estabilizar la red antes de cortar
                    time.sleep(2)
                    contexto.close()
                except Exception:
                    # Si el navegador ya se cerró a la fuerza por el Ctrl+C, ignoramos el error
                    pass


if __name__ == "__main__":
    iniciar_recoleccion_persistente()
